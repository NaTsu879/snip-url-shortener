from django.urls import path

from . import api, views

app_name = "links"

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("health/", views.health, name="health"),
    path("links/<slug:code>/stats/", views.stats, name="stats"),
    path("links/<slug:code>/qr.png", views.qr_code, name="qr"),
    path("api/links/", api.links_collection, name="api-links"),
    path("api/links/<slug:code>/", api.link_detail, name="api-link"),
    path("api/links/<slug:code>/stats/", api.link_stats, name="api-link-stats"),
    # Catch-all for short codes. Keep it last.
    path("<slug:code>", views.follow, name="redirect"),
]
