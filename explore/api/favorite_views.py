from __future__ import annotations

from django.db.models import Q
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse

from explore.models import Favorite

from .base import BaseJsonApiView
from .serializers import serialize_favorite
from .utils import (
    ApiError,
    api_json_response,
    build_list_payload,
    parse_fields_param,
    parse_json_object,
    parse_pagination,
    parse_sort_param,
    project_fields,
)
from .validators import (
    optional_str,
    require_owner_or_admin,
    validate_https_url,
    validate_record_id,
)

FAV_SORT_FIELDS: set[str] = {'created_at', 'title', 'provider'}
FAV_FIELDS: set[str] = {'id', 'record_id', 'title', 'image', 'url', 'provider', 'created_at'}


class FavoriteListApiView(BaseJsonApiView):
    """Ανάκτηση και εισαγωγή αγαπημένων εκθεμάτων του χρήστη."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {
        'get': ('explore.view_favorite',),
        'post': ('explore.add_favorite',),
    }

    def get(self, request: HttpRequest) -> JsonResponse:
        qs = Favorite.objects.filter(user=request.user)
        if record_id := request.GET.get('record_id', '').strip():
            qs = qs.filter(record_id=record_id)
        if query := request.GET.get('q', '').strip()[:200]:
            qs = qs.filter(
                Q(title__icontains=query)
                | Q(record_id__icontains=query)
                | Q(provider__icontains=query)
            )
        sort_by = parse_sort_param(request, FAV_SORT_FIELDS, '-created_at')
        fields = parse_fields_param(request, FAV_FIELDS)
        limit, offset = parse_pagination(request)
        qs = qs.order_by(sort_by, 'id')
        total = qs.count()
        items = [project_fields(serialize_favorite(f), fields) for f in qs[offset:offset + limit]]
        return api_json_response(build_list_payload(items, total, limit, offset))

    def post(self, request: HttpRequest) -> JsonResponse:
        data = parse_json_object(request)
        record_id = validate_record_id(data, required=True)
        title = optional_str(data, 'title', 500, default='Χωρίς τίτλο') or 'Χωρίς τίτλο'
        image = validate_https_url(data, 'image', 2000)
        provider = optional_str(data, 'provider', 300)
        if Favorite.objects.filter(user=request.user, record_id=record_id).exists():
            raise ApiError('Το έκθεμα βρίσκεται ήδη στα αγαπημένα.', 409)
        fav = Favorite.objects.create(
            user=request.user,
            record_id=record_id,
            title=title,
            image=image,
            url=f'https://www.europeana.eu/item{record_id}',
            provider=provider,
        )
        location = reverse('api_favorite_detail', args=[fav.pk])
        return api_json_response(serialize_favorite(fav), status=201, headers={'Location': location})


class FavoriteDetailApiView(BaseJsonApiView):
    """Ανάκτηση και διαγραφή συγκεκριμένου αγαπημένου."""

    http_method_names: list[str] = ['get', 'delete', 'head', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {
        'get': ('explore.view_favorite',),
        'delete': ('explore.delete_favorite',),
    }

    def _get_authorized(self, request: HttpRequest, pk: int) -> Favorite:
        fav = Favorite.objects.filter(pk=pk).first()
        if fav is None:
            raise ApiError('Το αγαπημένο δεν βρέθηκε.', 404)
        require_owner_or_admin(request.user, fav.user_id)
        return fav

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        return api_json_response(serialize_favorite(self._get_authorized(request, pk)))

    def delete(self, request: HttpRequest, pk: int) -> HttpResponse:
        self._get_authorized(request, pk).delete()
        return HttpResponse(status=204)