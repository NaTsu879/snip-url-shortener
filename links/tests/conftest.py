import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from links.models import Link

CHROME_DESKTOP = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()  # rate-limit counters live in the cache
    yield


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(username="alice@example.com", email="alice@example.com", password="pw-Alice-123")


@pytest.fixture
def other_user(db):
    return get_user_model().objects.create_user(username="bob@example.com", email="bob@example.com", password="pw-Bob-123")


@pytest.fixture
def auth_client(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def link(user):
    return Link.objects.create(owner=user, code="abc123", target_url="https://example.com/page")
