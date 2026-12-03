from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Link(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="links",
        help_text="Empty for links created by anonymous visitors.",
    )
    code = models.CharField(max_length=30, unique=True)  # unique => indexed
    target_url = models.URLField(max_length=2048)
    title = models.CharField(max_length=200, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code} -> {self.target_url}"

    @property
    def is_expired(self) -> bool:
        return self.expires_at is not None and self.expires_at <= timezone.now()

    def get_absolute_url(self):
        return reverse("links:redirect", args=[self.code])


class Click(models.Model):
    class Device(models.TextChoices):
        MOBILE = "mobile", "Mobile"
        TABLET = "tablet", "Tablet"
        DESKTOP = "desktop", "Desktop"
        BOT = "bot", "Bot"

    link = models.ForeignKey(Link, on_delete=models.CASCADE, related_name="clicks")
    clicked_at = models.DateTimeField(default=timezone.now, db_index=True)
    referrer = models.CharField(max_length=255, blank=True, help_text="Domain only, e.g. facebook.com")
    device = models.CharField(max_length=10, choices=Device.choices, default=Device.DESKTOP)
    browser = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["-clicked_at"]
        indexes = [models.Index(fields=["link", "clicked_at"], name="click_link_time_idx")]

    def __str__(self):
        return f"{self.link.code} @ {self.clicked_at:%Y-%m-%d %H:%M}"
