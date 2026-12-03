"""
Business logic for Snip, kept out of the views so it's easy to test.
"""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
import string
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from user_agents import parse as parse_user_agent

from .models import Click, Link

logger = logging.getLogger(__name__)

CODE_ALPHABET = string.ascii_letters + string.digits  # 62 characters
CODE_LENGTH = 6  # 62^6 ≈ 56 billion combinations
MAX_CODE_ATTEMPTS = 5
ALIAS_RE = re.compile(r"^[a-zA-Z0-9-]{3,30}$")
RESERVED_WORDS = {
    "admin", "api", "login", "logout", "signup", "dashboard", "links", "static", "media",
    "about", "help", "health", "settings", "account", "accounts", "snip", "www",
}


class SnipError(Exception):
    """An expected, user-facing error. Rendered as {"error": code, "message": message}."""

    def __init__(self, code: str, message: str, status: int = 400, field: str | None = None):
        super().__init__(message)
        self.code, self.message, self.status, self.field = code, message, status, field


# --------------------------------------------------------------------------- codes


def generate_code(length: int = CODE_LENGTH) -> str:
    """Random, unguessable code (not the database id, so links can't be enumerated)."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


# --------------------------------------------------------------------------- validation


def _own_hosts(request_host: str | None) -> set[str]:
    hosts = {h.lower().lstrip(".") for h in settings.ALLOWED_HOSTS if h and h != "*"}
    if request_host:
        hosts.add(request_host.split(":")[0].lower())
    return {h.removeprefix("www.") for h in hosts}


def validate_target_url(url: str, request_host: str | None = None) -> str:
    url = (url or "").strip()
    if not url:
        raise SnipError("invalid_url", "Paste a link to shorten.", field="url")
    if len(url) > 2048:
        raise SnipError("invalid_url", "That link is too long (2048 characters max).", field="url")

    scheme = urlsplit(url).scheme.lower()
    if scheme not in ("http", "https"):
        # blocks javascript:, data:, file:, ftp: ...
        raise SnipError("unsafe_url", "Only http:// and https:// links can be shortened.", field="url")
    # Check for self-links first: our own host may not pass URLValidator (e.g. a bare hostname).
    try:
        host = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        host = ""
    if host and host in _own_hosts(request_host):
        raise SnipError("self_link", "Links to Snip itself can't be shortened (it would loop).", field="url")
    try:
        URLValidator(schemes=["http", "https"])(url)
    except DjangoValidationError:
        raise SnipError("invalid_url", "That doesn't look like a valid link.", field="url") from None
    return url


def validate_alias(alias: str) -> str:
    alias = (alias or "").strip()
    if not ALIAS_RE.match(alias):
        raise SnipError(
            "invalid_alias", "Aliases are 3–30 characters: letters, numbers and dashes.", field="alias"
        )
    alias = alias.lower()
    if alias in RESERVED_WORDS:
        raise SnipError("reserved_alias", f"“{alias}” is reserved. Please pick another alias.", field="alias")
    return alias


def validate_expiry(value) -> datetime | None:
    if not value:
        return None
    try:
        dt = parse_datetime(value) if isinstance(value, str) else value
    except ValueError:
        dt = None
    if not isinstance(dt, datetime):
        dt = None
    if dt is None:
        raise SnipError("invalid_expiry", "Use a valid date and time for the expiry.", field="expires_at")
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    if dt <= timezone.now():
        raise SnipError("invalid_expiry", "The expiry date must be in the future.", field="expires_at")
    return dt


# --------------------------------------------------------------------------- creating links


def create_link(*, url: str, owner=None, alias: str = "", title: str = "", expires_at=None,
                request_host: str | None = None) -> Link:
    target = validate_target_url(url, request_host)
    expires = validate_expiry(expires_at)
    title = (title or "").strip()[:200]

    if alias:
        code = validate_alias(alias)
        try:
            with transaction.atomic():
                return Link.objects.create(owner=owner, code=code, target_url=target, title=title, expires_at=expires)
        except IntegrityError:
            raise SnipError("alias_taken", "That alias is already in use.", status=409, field="alias") from None

    # Let the unique constraint detect collisions instead of checking first (no race condition).
    for _ in range(MAX_CODE_ATTEMPTS):
        try:
            with transaction.atomic():
                return Link.objects.create(
                    owner=owner, code=generate_code(), target_url=target, title=title, expires_at=expires
                )
        except IntegrityError:
            logger.warning("Short code collision, retrying")
    raise SnipError("code_unavailable", "Couldn't generate a short code. Please try again.", status=503)


# --------------------------------------------------------------------------- rate limiting


def client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")


def check_rate_limit(request) -> None:
    """Anonymous visitors may create ANON_LINKS_PER_HOUR links per hour per IP."""
    if request.user.is_authenticated:
        return
    # The IP is only used as a hashed cache key, never stored in the database.
    ip_hash = hashlib.sha256(f"{settings.SECRET_KEY}:{client_ip(request)}".encode()).hexdigest()[:32]
    hour = timezone.now().strftime("%Y%m%d%H")
    key = f"rl:create:{ip_hash}:{hour}"
    try:
        cache.add(key, 0, timeout=3600)
        count = cache.incr(key)
    except Exception:  # cache table missing or unavailable: fail open, but say so
        logger.exception("Rate limit cache unavailable")
        return
    if count > settings.ANON_LINKS_PER_HOUR:
        raise SnipError(
            "rate_limited",
            f"Anonymous users can create {settings.ANON_LINKS_PER_HOUR} links per hour. Log in to create more.",
            status=429,
        )


# --------------------------------------------------------------------------- clicks


@dataclass
class ClientInfo:
    device: str
    browser: str
    referrer: str


def describe_client(user_agent: str, referer: str) -> ClientInfo:
    ua = parse_user_agent(user_agent or "")
    if ua.is_bot:
        device = Click.Device.BOT
    elif ua.is_tablet:
        device = Click.Device.TABLET
    elif ua.is_mobile:
        device = Click.Device.MOBILE
    else:
        device = Click.Device.DESKTOP
    browser = (ua.browser.family or "Other")[:30]
    host = (urlsplit(referer).hostname or "") if referer else ""
    return ClientInfo(device=device, browser=browser, referrer=host.lower().removeprefix("www.")[:255])


def record_click(link: Link, request) -> Click:
    info = describe_client(request.META.get("HTTP_USER_AGENT", ""), request.META.get("HTTP_REFERER", ""))
    # Visits that come from Snip's own pages (e.g. testing your link from the dashboard) count as direct.
    if info.referrer in _own_hosts(request.get_host()):
        info.referrer = ""
    return Click.objects.create(link=link, device=info.device, browser=info.browser, referrer=info.referrer)


# --------------------------------------------------------------------------- stats


def link_stats(link: Link, days: int = 30) -> dict:
    days = max(1, min(days, 365))
    today = timezone.localdate()
    start_date = today - timedelta(days=days - 1)
    start = timezone.make_aware(datetime.combine(start_date, time.min))
    clicks = link.clicks.filter(clicked_at__gte=start)

    per_day = {
        row["day"]: row["n"]
        for row in clicks.annotate(day=TruncDate("clicked_at")).values("day").annotate(n=Count("id")).order_by()
    }
    daily = [
        {"date": (start_date + timedelta(days=i)).isoformat(), "clicks": per_day.get(start_date + timedelta(days=i), 0)}
        for i in range(days)
    ]
    devices = {row["device"]: row["n"] for row in clicks.values("device").annotate(n=Count("id")).order_by("-n")}
    browsers = [
        {"browser": row["browser"] or "Other", "clicks": row["n"]}
        for row in clicks.values("browser").annotate(n=Count("id")).order_by("-n")[:5]
    ]
    top_referrers = [
        {"referrer": row["referrer"] or "direct", "clicks": row["n"]}
        for row in clicks.values("referrer").annotate(n=Count("id")).order_by("-n")[:5]
    ]
    return {
        "days": days,
        "total_clicks": sum(per_day.values()),
        "all_time_clicks": link.clicks.count(),
        "daily": daily,
        "devices": devices,
        "browsers": browsers,
        "top_referrers": top_referrers,
    }
