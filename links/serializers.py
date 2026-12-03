from django.urls import reverse

from .models import Link


def link_to_dict(link: Link, request, clicks: int | None = None) -> dict:
    """JSON shape of a link, used by the API and the page's JavaScript."""
    return {
        "code": link.code,
        "short_url": request.build_absolute_uri(reverse("links:redirect", args=[link.code])),
        "target_url": link.target_url,
        "title": link.title,
        "expires_at": link.expires_at.isoformat() if link.expires_at else None,
        "is_active": link.is_active,
        "is_expired": link.is_expired,
        "created_at": link.created_at.isoformat(),
        "clicks": clicks if clicks is not None else getattr(link, "click_count", None),
        "qr_url": reverse("links:qr", args=[link.code]),
        "stats_url": reverse("links:stats", args=[link.code]) if link.owner_id else None,
    }
