from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    # links.urls ends with the catch-all /<code> redirect, so it must come last
    path("", include("links.urls")),
]

handler404 = "links.views.not_found"
handler500 = "links.views.server_error"
