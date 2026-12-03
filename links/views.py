import io

import qrcode
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie

from . import services
from .forms import ShortenForm
from .models import Link


@ensure_csrf_cookie
def home(request):
    form = ShortenForm(request.POST or None)
    created = None
    status = 200
    if request.method == "POST" and form.is_valid():
        # No-JavaScript fallback; the page's JS normally calls /api/links/ instead.
        try:
            services.check_rate_limit(request)
            created = services.create_link(
                url=form.cleaned_data["url"],
                alias=form.cleaned_data["alias"],
                title=form.cleaned_data["title"],
                expires_at=form.cleaned_data["expires_at"],
                owner=request.user if request.user.is_authenticated else None,
                request_host=request.get_host(),
            )
            form = ShortenForm()
        except services.SnipError as exc:
            form.add_error(exc.field if exc.field in form.fields else None, exc.message)
            status = exc.status

    recent = []
    if request.user.is_authenticated:
        recent = Link.objects.filter(owner=request.user).annotate(click_count=Count("clicks"))[:5]
    context = {"form": form, "recent": recent, "created": created}
    if created:
        context["created_url"] = request.build_absolute_uri(created.get_absolute_url())
    return render(request, "home.html", context, status=status)


@login_required
@ensure_csrf_cookie
def dashboard(request):
    links = Link.objects.filter(owner=request.user).annotate(click_count=Count("clicks"))
    return render(request, "dashboard.html", {"links": links})


@login_required
def stats(request, code: str):
    link = Link.objects.filter(code=code, owner=request.user).first()
    if link is None:
        raise Http404
    return render(request, "stats.html", {"link": link, "short_url": request.build_absolute_uri(link.get_absolute_url())})


def qr_code(request, code: str):
    """PNG QR code for a short link. ?download=1 makes the browser save it."""
    link = Link.objects.filter(code=code).first()
    if link is None:
        raise Http404
    img = qrcode.make(request.build_absolute_uri(link.get_absolute_url()), box_size=8, border=2)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    response = HttpResponse(buffer.getvalue(), content_type="image/png")
    response["Cache-Control"] = "public, max-age=86400"
    if request.GET.get("download"):
        response["Content-Disposition"] = f'attachment; filename="snip-{link.code}.png"'
    return response


@never_cache  # browsers must not cache the redirect, or repeat clicks wouldn't be counted
def follow(request, code: str):
    # "/login" without the slash would otherwise land here
    if code.lower() in services.RESERVED_WORDS:
        return redirect(f"/{code.lower()}/")

    link = Link.objects.filter(code=code).first()
    if link is None and code != code.lower():
        link = Link.objects.filter(code=code.lower()).first()  # custom aliases are stored lower-case
    if link is None or not link.is_active:
        return not_found(request, None)
    if link.is_expired:
        return render(request, "errors/expired.html", {"link": link}, status=410)

    services.record_click(link, request)
    return redirect(link.target_url)  # HTTP 302, deliberately not 301 (see README)


def not_found(request, exception=None):
    return render(request, "errors/404.html", status=404)


def server_error(request):
    return render(request, "errors/500.html", status=500)


def health(request):
    return HttpResponse("ok", content_type="text/plain")
