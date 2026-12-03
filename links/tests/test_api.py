import json
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from links.models import Click, Link

pytestmark = pytest.mark.django_db


def post_json(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")


def patch_json(client, url, data):
    return client.patch(url, data=json.dumps(data), content_type="application/json")


def test_anonymous_user_can_create_a_link(client):
    res = post_json(client, "/api/links/", {"url": "https://example.com/long/path"})
    assert res.status_code == 201
    body = res.json()
    assert len(body["code"]) == 6
    assert body["short_url"] == f"http://testserver/{body['code']}"
    assert body["stats_url"] is None  # anonymous links have no owner to see stats
    assert Link.objects.get().owner is None


def test_logged_in_user_owns_the_link(auth_client, user):
    res = post_json(auth_client, "/api/links/", {"url": "https://example.com", "alias": "my-site", "title": "Mine"})
    assert res.status_code == 201
    assert res.json()["code"] == "my-site"
    assert res.json()["stats_url"] == "/links/my-site/stats/"
    assert Link.objects.get().owner == user


def test_errors_use_the_standard_shape(client, link):
    res = post_json(client, "/api/links/", {"url": "javascript:alert(1)"})
    assert res.status_code == 400
    assert res.json() == {"error": "unsafe_url", "message": "Only http:// and https:// links can be shortened.",
                          "field": "url"}

    res = post_json(client, "/api/links/", {"url": "https://example.com", "alias": "abc123"})
    assert res.status_code == 409
    assert res.json()["error"] == "alias_taken"
    assert res.json()["message"] == "That alias is already in use."


def test_invalid_json_body(client):
    res = client.post("/api/links/", data="{not json", content_type="application/json")
    assert res.status_code == 400
    assert res.json()["error"] == "invalid_json"


def test_listing_requires_login(client):
    res = client.get("/api/links/")
    assert res.status_code == 401
    assert res.json()["error"] == "login_required"


def test_list_shows_only_my_links_with_click_counts(auth_client, link, other_user):
    Link.objects.create(owner=other_user, code="theirs", target_url="https://example.org")
    Click.objects.create(link=link)
    results = auth_client.get("/api/links/").json()["results"]
    assert [(r["code"], r["clicks"]) for r in results] == [("abc123", 1)]


def test_search(auth_client, user, link):
    Link.objects.create(owner=user, code="other1", target_url="https://python.org", title="Python")
    results = auth_client.get("/api/links/?q=python").json()["results"]
    assert [r["code"] for r in results] == ["other1"]


def test_patch_title_expiry_and_active(auth_client, link):
    future = (timezone.now() + timedelta(days=3)).isoformat()
    res = patch_json(auth_client, "/api/links/abc123/", {"title": "New", "expires_at": future, "is_active": False})
    assert res.status_code == 200
    link.refresh_from_db()
    assert (link.title, link.is_active) == ("New", False)
    assert link.expires_at is not None

    res = patch_json(auth_client, "/api/links/abc123/", {"is_active": "yes"})
    assert res.status_code == 400


def test_delete(auth_client, link):
    assert auth_client.delete("/api/links/abc123/").status_code == 204
    assert not Link.objects.exists()


def test_cannot_see_edit_or_delete_other_users_links(link, other_user):
    intruder = Client()
    intruder.force_login(other_user)
    assert intruder.get("/api/links/abc123/").status_code == 404
    assert patch_json(intruder, "/api/links/abc123/", {"is_active": False}).status_code == 404
    assert intruder.delete("/api/links/abc123/").status_code == 404
    assert intruder.get("/api/links/abc123/stats/").status_code == 404
    assert intruder.get("/links/abc123/stats/").status_code == 404
    assert Link.objects.filter(code="abc123", is_active=True).exists()


def test_stats_aggregation(auth_client, link):
    now = timezone.now()
    Click.objects.bulk_create(
        [Click(link=link, clicked_at=now, device="mobile", browser="Chrome Mobile", referrer="facebook.com")
         for _ in range(3)]
        + [Click(link=link, clicked_at=now - timedelta(days=1), device="desktop", browser="Chrome", referrer="")
           for _ in range(2)]
        + [Click(link=link, clicked_at=now - timedelta(days=40), device="tablet", browser="Safari", referrer="")]
    )
    data = auth_client.get("/api/links/abc123/stats/?days=7").json()
    assert data["total_clicks"] == 5  # the 40-day-old click is outside the range
    assert data["all_time_clicks"] == 6
    assert len(data["daily"]) == 7
    assert data["daily"][-1]["clicks"] == 3
    assert data["daily"][-2]["clicks"] == 2
    assert data["devices"] == {"mobile": 3, "desktop": 2}
    assert data["top_referrers"][0] == {"referrer": "facebook.com", "clicks": 3}
    assert {"referrer": "direct", "clicks": 2} in data["top_referrers"]


def test_stats_page_renders_for_owner(auth_client, link):
    res = auth_client.get("/links/abc123/stats/")
    assert res.status_code == 200
    assert b"/abc123" in res.content


def test_anonymous_rate_limit(client, settings):
    settings.ANON_LINKS_PER_HOUR = 3
    for i in range(3):
        assert post_json(client, "/api/links/", {"url": f"https://example.com/{i}"}).status_code == 201
    res = post_json(client, "/api/links/", {"url": "https://example.com/4"})
    assert res.status_code == 429
    assert res.json()["error"] == "rate_limited"


def test_logged_in_users_are_not_rate_limited(auth_client, settings):
    settings.ANON_LINKS_PER_HOUR = 1
    for i in range(3):
        assert post_json(auth_client, "/api/links/", {"url": f"https://example.com/{i}"}).status_code == 201


def test_home_form_works_without_javascript(client):
    res = client.post("/", {"url": "https://example.com/no-js", "alias": "nojs-link"})
    assert res.status_code == 200
    assert b"http://testserver/nojs-link" in res.content
    assert Link.objects.filter(code="nojs-link").exists()


def test_dashboard_requires_login(client):
    res = client.get("/dashboard/")
    assert res.status_code == 302
    assert res["Location"].startswith("/login/")


def test_dashboard_lists_my_links(auth_client, link):
    res = auth_client.get("/dashboard/")
    assert res.status_code == 200
    assert b"/abc123" in res.content
