import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Link",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=30, unique=True)),
                ("target_url", models.URLField(max_length=2048)),
                ("title", models.CharField(blank=True, max_length=200)),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        help_text="Empty for links created by anonymous visitors.",
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="links",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Click",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("clicked_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("referrer", models.CharField(blank=True, help_text="Domain only, e.g. facebook.com", max_length=255)),
                (
                    "device",
                    models.CharField(
                        choices=[("mobile", "Mobile"), ("tablet", "Tablet"), ("desktop", "Desktop"), ("bot", "Bot")],
                        default="desktop",
                        max_length=10,
                    ),
                ),
                ("browser", models.CharField(blank=True, max_length=30)),
                (
                    "link",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="clicks", to="links.link"
                    ),
                ),
            ],
            options={
                "ordering": ["-clicked_at"],
                "indexes": [models.Index(fields=["link", "clicked_at"], name="click_link_time_idx")],
            },
        ),
    ]
