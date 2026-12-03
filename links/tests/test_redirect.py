from datetime import timedelta

import pytest
from django.utils import timezone

from links.models import Click, Link

from .conftest import CHROME_DESKTOP, GOOGLEBOT, IPHONE

pytestmark = pytest.mark.django_db


def test_redirect_is_302_and_counts_a_click(client, link):
    res = client.get("/abc123", HTTP_USER_AGENT=IPHONE, HTTP_REFERER="https://l.facebook.com/x")
    assert res.status_code == 302  # not 301: browsers would cache it and skip counting
    assert res["Location"] == "https://example.com/page"
    assert "no-cache" in res.get("Cache-Control", "") or "max-age=0" in res.get("Cache-Control", "")
    click = Click.objects.get()
    assert (click.device, click.browser, click.referrer) == ("mobile", "Mobile Safari", "l.facebook.com")


def test_every_visit_is_counted(client, link):
    for _ in range(3):
        client.get("/abc123", HTTP_USER_AGENT=CHROME_DESKTOP)
    assert link.clicks.count() == 3


def test_bots_are_recorded_as_bots(client, link):
    client.get("/abc123", HTTP_USER_AGENT=GOOGLEBOT)
    assert Click.objects.get().device == "bot"


def test_unknown_code_is_404(client, db):
    res = client.get("/nope99")
    assert res.status_code == 404
    assert b"doesn't exist" in res.content


def test_disabled_link_is_404_and_not_counted(client, link):
    Link.objects.filter(pk=link.pk).update(is_active=False)
    assert client.get("/abc123").status_code == 404
    assert Click.objects.count() == 0


def test_expired_link_shows_friendly_page(client, link):
    Link.objects.filter(pk=link.pk).update(expires_at=timezone.now() - timedelta(hours=1))
    res = client.get("/abc123")
    assert res.status_code == 410
    assert b"This link has expired" in res.content
    assert Click.objects.count() == 0


def test_alias_lookup_is_case_insensitive(client, user):
    Link.objects.create(owner=user, code="my-portfolio", target_url="https://example.com")
    assert client.get("/My-Portfolio").status_code == 302


def test_reserved_word_without_slash_goes_to_the_page(client, db):
    res = client.get("/login")
    assert res.status_code == 302
    assert res["Location"] == "/login/"


def test_qr_code_is_a_png(client, link):
    res = client.get("/links/abc123/qr.png")
    assert res.status_code == 200
    assert res["Content-Type"] == "image/png"
    assert res.content[:8] == b"\x89PNG\r\n\x1a\n"
    download = client.get("/links/abc123/qr.png?download=1")
    assert "attachment" in download["Content-Disposition"]
