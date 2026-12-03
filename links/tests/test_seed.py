import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from links.models import Click, Link

pytestmark = pytest.mark.django_db


def test_seed_demo_creates_data_and_is_idempotent():
    call_command("seed_demo")
    links, clicks = Link.objects.count(), Click.objects.count()
    assert links == 12
    assert 2900 <= clicks <= 3000
    assert Link.objects.filter(is_active=False).count() == 1
    assert Link.objects.filter(expires_at__isnull=False).count() == 2

    call_command("seed_demo")  # nothing changes
    assert (Link.objects.count(), Click.objects.count()) == (links, clicks)

    call_command("seed_demo", reset=True)
    assert Link.objects.count() == 12
    assert get_user_model().objects.filter(username="demo@snip.dev").count() == 1


def test_demo_user_can_log_in(client, settings):
    call_command("seed_demo")
    assert client.login(username="demo@snip.dev", password=settings.DEMO_PASSWORD)
