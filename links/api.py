"""
Small JSON API used by the pages' own JavaScript.

Errors always look like: {"error": "alias_taken", "message": "That alias is already in use."}
"""

import json
from functools import wraps

from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods

from . import services
from .models import Link
from .serializers import link_to_dict
from .services import SnipError


def error(code: str, message: str, status: int = 400, field: str | None = None) -> JsonResponse:
    body = {"error": code, "message": message}
    if field:
        body["field"] = field
    return JsonResponse(body, status=status)


def json_errors(view):
    """Turn SnipError into the standard JSON error response."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except SnipError as exc:
            return error(exc.code, exc.message, exc.status, exc.field)

    return wrapper


def read_json(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise SnipError("invalid_json", "The request body must be JSON.") from None
    if not isinstance(data, dict):
        raise SnipError("invalid_json", "The request body must be a JSON object.")
    return data


def own_link(request, code: str) -> Link:
    """The user's own link, or a 404 (never reveal that someone else's link exists)."""
    if not request.user.is_authenticated:
        raise SnipError("login_required", "Log in to manage links.", status=401)
    link = Link.objects.filter(code=code, owner=request.user).first()
    if link is None:
        raise SnipError("not_found", "Link not found.", status=404)
    return link


@json_errors
@require_http_methods(["GET", "POST"])
def links_collection(request):
    if request.method == "POST":
        services.check_rate_limit(request)
        data = read_json(request)
        link = services.create_link(
            url=data.get("url", ""),
            alias=data.get("alias", ""),
            title=data.get("title", ""),
            expires_at=data.get("expires_at"),
            owner=request.user if request.user.is_authenticated else None,
            request_host=request.get_host(),
        )
        return JsonResponse(link_to_dict(link, request, clicks=0), status=201)

    if not request.user.is_authenticated:
        return error("login_required", "Log in to see your links.", 401)
    links = Link.objects.filter(owner=request.user).annotate(click_count=Count("clicks"))
    query = request.GET.get("q", "").strip()
    if query:
        links = links.filter(Q(code__icontains=query) | Q(target_url__icontains=query) | Q(title__icontains=query))
    return JsonResponse({"results": [link_to_dict(link, request) for link in links[:500]]})


@json_errors
@require_http_methods(["GET", "PATCH", "DELETE"])
def link_detail(request, code: str):
    link = own_link(request, code)

    if request.method == "DELETE":
        link.delete()
        return HttpResponse(status=204)

    if request.method == "PATCH":
        data = read_json(request)
        fields = []
        if "title" in data:
            link.title = str(data["title"] or "").strip()[:200]
            fields.append("title")
        if "expires_at" in data:
            link.expires_at = services.validate_expiry(data["expires_at"])
            fields.append("expires_at")
        if "is_active" in data:
            if not isinstance(data["is_active"], bool):
                raise SnipError("invalid_value", "is_active must be true or false.", field="is_active")
            link.is_active = data["is_active"]
            fields.append("is_active")
        if fields:
            link.save(update_fields=fields)

    return JsonResponse(link_to_dict(link, request, clicks=link.clicks.count()))


@json_errors
@require_http_methods(["GET"])
def link_stats(request, code: str):
    link = own_link(request, code)
    try:
        days = int(request.GET.get("days", 30))
    except ValueError:
        raise SnipError("invalid_value", "days must be a number.", field="days") from None
    return JsonResponse(services.link_stats(link, days))
