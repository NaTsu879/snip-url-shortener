"""
python manage.py seed_demo           # does nothing if the demo data already exists
python manage.py seed_demo --reset   # wipe and recreate

Creates the demo user, 12 links (some expired or disabled) and ~3,000 clicks over the
last 30 days: more on weekdays, mostly mobile, from Facebook, LinkedIn, WhatsApp and
direct visits. A fixed random seed makes every reset look the same.
"""

import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from links.models import Click, Link
from links.services import CODE_ALPHABET, CODE_LENGTH

DEMO_EMAIL = "demo@snip.dev"
DAYS = 30

# code, target, title, popularity weight, state ("active" | "expired" | "disabled")
LINKS = [
    ("my-portfolio", "https://github.com/", "Portfolio (GitHub profile)", 9, "active"),
    ("cv-2026", "https://www.linkedin.com/", "CV on LinkedIn", 7, "active"),
    ("dhaka-meetup", "https://www.meetup.com/", "Dhaka Python meetup signup", 6, "active"),
    ("django-notes", "https://docs.djangoproject.com/en/5.1/", "Django notes", 5, "active"),
    ("fall-sale", "https://www.example.com/sale", "Fall sale (ended)", 4, "expired"),
    ("hackathon", "https://www.example.org/hackathon", "Hackathon form", 3, "expired"),
    ("old-blog", "https://www.example.net/blog", "Old blog (moved)", 2, "disabled"),
    (None, "https://developer.mozilla.org/en-US/docs/Web/JavaScript", "MDN JavaScript guide", 4, "active"),
    (None, "https://www.postgresql.org/docs/16/indexes.html", "Postgres index docs", 2, "active"),
    (None, "https://realpython.com/", "Python tutorials", 3, "active"),
    (None, "https://news.ycombinator.com/", "", 1, "active"),
    (None, "https://www.w3.org/WAI/fundamentals/accessibility-intro/", "Accessibility intro", 1, "active"),
]

REFERRERS = [("facebook.com", 30), ("", 26), ("linkedin.com", 18), ("l.wa.me", 12), ("t.co", 6), ("google.com", 5),
             ("reddit.com", 3)]
DEVICES = [("mobile", 62), ("desktop", 33), ("tablet", 3), ("bot", 2)]
BROWSERS = {
    "mobile": [("Chrome Mobile", 60), ("Mobile Safari", 25), ("Samsung Internet", 10), ("Facebook", 5)],
    "tablet": [("Mobile Safari", 60), ("Chrome Mobile", 40)],
    "desktop": [("Chrome", 65), ("Edge", 15), ("Firefox", 12), ("Safari", 8)],
    "bot": [("Googlebot", 50), ("FacebookBot", 50)],
}
TOTAL_CLICKS = 3000


def pick(rng, weighted):
    values, weights = zip(*weighted, strict=True)
    return rng.choices(values, weights=weights, k=1)[0]


class Command(BaseCommand):
    help = "Create the demo user, links and clicks."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo user and recreate everything.")

    @transaction.atomic
    def handle(self, *args, **opts):
        User = get_user_model()
        existing = User.objects.filter(username=DEMO_EMAIL).first()
        if existing and not opts["reset"]:
            self.stdout.write(self.style.WARNING("Demo data already exists. Use --reset to recreate it."))
            return
        if existing:
            existing.delete()  # cascades to links and clicks

        rng = random.Random(2026)
        now = timezone.now()
        user = User.objects.create_user(username=DEMO_EMAIL, email=DEMO_EMAIL, password=settings.DEMO_PASSWORD)

        links = []
        for i, (code, target, title, weight, state) in enumerate(LINKS):
            created = now - timedelta(days=DAYS + 2 - i)
            link = Link(
                owner=user,
                code=code or "".join(rng.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH)),
                target_url=target,
                title=title,
                created_at=created,
                is_active=state != "disabled",
                expires_at=now - timedelta(days=rng.randint(3, 12)) if state == "expired" else None,
            )
            links.append((link, weight, state))
        Link.objects.bulk_create([link for link, _, _ in links])

        clicks = []
        weighted_links = [(link, weight) for link, weight, _ in links]
        while len(clicks) < TOTAL_CLICKS:
            link = pick(rng, weighted_links)
            day = rng.randrange(DAYS)
            when = now - timedelta(days=day, hours=rng.randrange(24), minutes=rng.randrange(60))
            # weekdays are busier (Bangladesh weekend: Friday and Saturday)
            if when.weekday() in (4, 5) and rng.random() < 0.45:
                continue
            # links stop receiving clicks once they expire or are disabled
            if link.expires_at and when > link.expires_at:
                continue
            if when < link.created_at:
                continue
            device = pick(rng, DEVICES)
            clicks.append(Click(link=link, clicked_at=when, referrer=pick(rng, REFERRERS), device=device,
                                browser=pick(rng, BROWSERS[device])))
        Click.objects.bulk_create(clicks, batch_size=1000)

        self.stdout.write(self.style.SUCCESS(f"Created {len(links)} links and {len(clicks)} clicks."))
        self.stdout.write(f"Log in with {DEMO_EMAIL} / {settings.DEMO_PASSWORD}")
