from django.contrib import admin

from .models import Click, Link


@admin.register(Link)
class LinkAdmin(admin.ModelAdmin):
    list_display = ("code", "target_url", "owner", "is_active", "expires_at", "created_at")
    list_filter = ("is_active",)
    search_fields = ("code", "target_url", "title", "owner__email")


@admin.register(Click)
class ClickAdmin(admin.ModelAdmin):
    list_display = ("link", "clicked_at", "device", "browser", "referrer")
    list_filter = ("device", "browser")
    date_hierarchy = "clicked_at"
