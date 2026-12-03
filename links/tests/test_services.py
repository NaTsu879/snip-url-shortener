import re
from datetime import timedelta

import pytest
from django.utils import timezone

from links import services
from links.models import Link
from links.services import SnipError

pytestmark = pytest.mark.django_db


def test_generated_code_is_six_url_safe_characters():
    for _ in range(50):
        assert re.fullmatch(r"[A-Za-z0-9]{6}", services.generate_code())


def test_collision_is_retried(monkeypatch):
    Link.objects.create(code="AAAAAA", target_url="https://example.com")
    codes = iter(["AAAAAA", "AAAAAA", "BBBBBB"])
    monkeypatch.setattr(services, "generate_code", lambda: next(codes))
    link = services.create_link(url="https://example.org")
    assert link.code == "BBBBBB"


def test_gives_up_after_max_attempts(monkeypatch):
    Link.objects.create(code="AAAAAA", target_url="https://example.com")
    monkeypatch.setattr(services, "generate_code", lambda: "AAAAAA")
    with pytest.raises(SnipError) as exc:
        services.create_link(url="https://example.org")
    assert exc.value.code == "code_unavailable"


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,hi", "ftp://example.com/file", "file:///etc/passwd"])
def test_unsafe_schemes_are_rejected(url):
    with pytest.raises(SnipError) as exc:
        services.validate_target_url(url)
    assert exc.value.code == "unsafe_url"


@pytest.mark.parametrize("url", ["", "   ", "https://", "http://not a url", "https://" + "a" * 2050 + ".com"])
def test_invalid_urls_are_rejected(url):
    with pytest.raises(SnipError):
        services.validate_target_url(url)


@pytest.mark.parametrize("url", ["https://testserver/abc", "http://www.testserver/x", "https://localhost/"])
def test_links_to_snip_itself_are_rejected(url):
    with pytest.raises(SnipError) as exc:
        services.validate_target_url(url, request_host="testserver")
    assert exc.value.code == "self_link"


def test_valid_url_is_accepted():
    assert services.validate_target_url("  https://example.com/a?b=c#d ") == "https://example.com/a?b=c#d"


@pytest.mark.parametrize("alias", ["ab", "a" * 31, "has space", "under_score", "émoji", "dots.no"])
def test_bad_aliases_are_rejected(alias):
    with pytest.raises(SnipError) as exc:
        services.validate_alias(alias)
    assert exc.value.code == "invalid_alias"


@pytest.mark.parametrize("alias", ["admin", "API", "login", "Dashboard"])
def test_reserved_aliases_are_rejected(alias):
    with pytest.raises(SnipError) as exc:
        services.validate_alias(alias)
    assert exc.value.code == "reserved_alias"


def test_alias_is_lowercased_and_must_be_unique():
    link = services.create_link(url="https://example.com", alias="My-Portfolio")
    assert link.code == "my-portfolio"
    with pytest.raises(SnipError) as exc:
        services.create_link(url="https://example.org", alias="my-portfolio")
    assert exc.value.code == "alias_taken"
    assert exc.value.status == 409


def test_expiry_must_be_in_the_future():
    with pytest.raises(SnipError):
        services.validate_expiry((timezone.now() - timedelta(minutes=1)).isoformat())
    future = timezone.now() + timedelta(days=1)
    assert services.validate_expiry(future.isoformat()) == future
    with pytest.raises(SnipError):
        services.validate_expiry("not a date")


@pytest.mark.parametrize(
    "ua,device,browser",
    [
        ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
         "desktop", "Chrome"),
        ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
         "Version/17.0 Mobile/15E148 Safari/604.1", "mobile", "Mobile Safari"),
        ("Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
         "Version/17.0 Mobile/15E148 Safari/604.1", "tablet", "Mobile Safari"),
        ("Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", "bot", "Googlebot"),
    ],
)
def test_describe_client(ua, device, browser):
    info = services.describe_client(ua, "https://www.facebook.com/some/post?id=1")
    assert info.device == device
    assert info.browser == browser
    assert info.referrer == "facebook.com"  # domain only, www stripped


def test_missing_referrer_is_blank():
    assert services.describe_client("", "").referrer == ""
