from __future__ import annotations

from typing import Any

import requests
from django.core.cache import cache
from django.http import HttpRequest, JsonResponse

from explore.models import Collection, CollectionItem, Favorite
from explore.services import EuropeanaClient, build_map_point_from_object
from explore.services.europeana import build_search_filters, parse_search_item

from .base import BaseJsonApiView
from .utils import (
    ApiError,
    api_json_response,
    build_list_payload,
    parse_fields_param,
    parse_pagination,
    project_fields,
)
from .validators import is_owner_or_admin


FILTER_OPTIONS: dict[str, list[tuple[str, str]]] = {
    'country': [
        ('Greece', 'Ελλάδα'), ('Italy', 'Ιταλία'), ('France', 'Γαλλία'),
        ('Germany', 'Γερμανία'), ('Spain', 'Ισπανία'),
        ('United Kingdom', 'Ηνωμένο Βασίλειο'), ('Netherlands', 'Ολλανδία'),
    ],
    'period': [
        ('ancient', 'Αρχαιότητα (έως 500 μ.Χ.)'),
        ('byzantine', 'Βυζαντινή περίοδος (500–1453)'),
        ('renaissance', 'Αναγέννηση (1400–1600)'),
        ('modern', 'Νεότερη εποχή (1601–1900)'),
        ('contemporary', 'Σύγχρονη εποχή (1901–σήμερα)'),
    ],
    'type': [
        ('IMAGE', 'Εικόνες'), ('TEXT', 'Κείμενα'), ('SOUND', 'Ήχος'),
        ('VIDEO', 'Βίντεο'), ('3D', 'Τρισδιάστατα'),
    ],
    'rights': [('open', 'Δυνατότητα επαναχρησιμοποίησης')],
}
SEARCH_ITEM_FIELDS: set[str] = {
    'title', 'record_id', 'description', 'image', 'url',
    'provider', 'country', 'is_favorite', 'favorite_id',
}
MAP_POINT_FIELDS: set[str] = {
    'lat', 'lon', 'lng', 'record_id', 'title', 'description',
    'provider', 'country', 'image', 'url',
}
MAP_POINT_CACHE_TTL: int = 3600
MAP_DEFAULT_ROWS: int = 36
MAP_MAX_OFFSET: int = 10000
MAP_EMPTY_MSG: str = 'Πληκτρολόγησε όρο αναζήτησης.'
MAP_INFO_MSG: str = (
    'Εμφανίζονται μόνο αντικείμενα με πραγματικές γεωγραφικές συντεταγμένες στα μεταδεδομένα.'
)

def _parse_validated_filters(request: HttpRequest) -> dict[str, str]:
    selected: dict[str, str] = {}
    for key, options in FILTER_OPTIONS.items():
        val = request.GET.get(key, '').strip()
        if val and val not in dict(options):
            raise ApiError(f'Μη έγκυρη τιμή για το φίλτρο "{key}".', 400)
        selected[key] = val
    selected['provider'] = request.GET.get('provider', '').strip()[:100]
    return selected


def _favorite_map(request: HttpRequest) -> dict[str, int]:
    if not request.user.is_authenticated:
        return {}
    return dict(Favorite.objects.filter(user=request.user).values_list('record_id', 'pk'))


def _fetch_europeana_page(
    query: str, selected: dict[str, str], limit: int, offset: int
) -> tuple[list[dict[str, Any]], int]:
    client = EuropeanaClient()
    if not client.api_key:
        raise ApiError('Δεν έχει οριστεί EUROPEANA_API_KEY στο .env.', 503)
    params: dict[str, Any] = {
        'query': query, 'rows': limit, 'start': offset + 1, 'profile': 'standard',
    }
    if fq := build_search_filters(selected):
        params['qf'] = fq
    try:
        data = client.search_raw(params)
    except requests.Timeout as exc:
        raise ApiError('Η Europeana καθυστέρησε να απαντήσει.', 504) from exc
    except (requests.RequestException, ValueError, TypeError) as exc:
        raise ApiError('Η αναζήτηση στη Europeana απέτυχε.', 502) from exc
    items = [parse_search_item(it) for it in data.get('items', [])]
    return items, int(data.get('totalResults') or 0)


def _parse_collection_id_param(request: HttpRequest) -> int | None:
    raw = request.GET.get('collection_id', '').strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise ApiError('Η παράμετρος "collection_id" πρέπει να είναι ακέραιος.', 400) from exc
    if value < 1:
        raise ApiError('Η παράμετρος "collection_id" πρέπει να είναι >= 1.', 400)
    return value


def _get_visible_collection(request: HttpRequest, collection_id: int) -> Collection:
    col = Collection.objects.filter(pk=collection_id).prefetch_related('items').first()
    if col is None:
        raise ApiError('Η συλλογή δεν βρέθηκε.', 404)
    if col.is_public or is_owner_or_admin(request.user, col.owner_id):
        return col
    if not request.user.is_authenticated:
        raise ApiError('Απαιτείται έγκυρο Bearer token για ιδιωτική συλλογή.', 401)
    raise ApiError('Δεν έχετε δικαίωμα προβολής αυτής της συλλογής.', 403)


def _matches_point_filters(point: dict[str, Any], selected: dict[str, str]) -> bool:
    country = selected.get('country', '').lower()
    provider = selected.get('provider', '').lower()
    if country and country not in str(point.get('country', '')).lower():
        return False
    if provider and provider not in str(point.get('provider', '')).lower():
        return False
    return True


def _resolve_collection_item_point(
    client: EuropeanaClient, item: CollectionItem
) -> dict[str, Any] | None:
    if not item.record_id.startswith('/'):
        return None
    cache_key = f'mnemia_map_point:{item.record_id}'
    if (cached := cache.get(cache_key)) is not None:
        return cached or None
    obj = client.fetch_record_object(item.record_id)
    if obj is None:
        return None
    point = build_map_point_from_object(item.record_id, obj, item.title, item.url)
    cache.set(cache_key, point or False, MAP_POINT_CACHE_TTL)
    return point


def _fetch_collection_map_points(
    col: Collection, selected: dict[str, str], rows: int, offset: int
) -> tuple[list[dict[str, Any]], int]:
    client = EuropeanaClient()
    if not client.api_key:
        raise ApiError('Δεν έχει οριστεί EUROPEANA_API_KEY στο .env.', 503)
    items = list(col.items.order_by('id')[offset:offset + rows])
    points: list[dict[str, Any]] = []
    for item in items:
        if (pt := _resolve_collection_item_point(client, item)) and _matches_point_filters(pt, selected):
            points.append(pt)
    return points, len(items)


def _map_response(
    points: list[dict[str, Any]], checked: int,
    fields: set[str] | None, message: str, private_cache: bool,
) -> JsonResponse:
    projected = [project_fields(pt, fields) for pt in points]
    payload: dict[str, Any] = {
        'count': len(projected), 'checked': checked, 'points': projected, 'message': message,
    }
    response = api_json_response(payload)
    if private_cache:
        response['Cache-Control'] = 'no-store'
    return response


def _handle_collection_map(
    request: HttpRequest, collection_id: int, selected: dict[str, str],
    rows: int, offset: int, fields: set[str] | None,
) -> JsonResponse:
    col = _get_visible_collection(request, collection_id)
    points, checked = _fetch_collection_map_points(col, selected, rows, offset)
    is_priv = request.user.is_authenticated or not col.is_public
    return _map_response(points, checked, fields, MAP_INFO_MSG, private_cache=is_priv)


def _handle_search_map(
    request: HttpRequest, selected: dict[str, str],
    rows: int, offset: int, fields: set[str] | None,
) -> JsonResponse:
    if 'q' in request.GET and not request.GET.get('q', '').strip():
        return _map_response([], 0, fields, MAP_EMPTY_MSG, request.user.is_authenticated)
    query = request.GET.get('q', 'ancient Greece').strip()[:200]
    points, checked, error, status = EuropeanaClient().fetch_map_points_with_status(
        query, rows=rows, offset=offset, filters=selected
    )
    if error:
        raise ApiError(error, status)
    return _map_response(points, checked, fields, MAP_INFO_MSG, request.user.is_authenticated)


def _parse_map_window(request: HttpRequest) -> tuple[int, int]:
    limit, offset = parse_pagination(request)
    if offset > MAP_MAX_OFFSET:
        raise ApiError(f'Η παράμετρος offset υπερβαίνει το επιτρεπτό όριο ({MAP_MAX_OFFSET}).', 400)
    rows = limit if 'limit' in request.GET else MAP_DEFAULT_ROWS
    return rows, offset


class SearchApiView(BaseJsonApiView):
    """Αναζήτηση τεκμηρίων Europeana μέσω backend με φίλτρα και limit/offset."""

    http_method_names: list[str] = ['get', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)

    def get(self, request: HttpRequest) -> JsonResponse:
        query = request.GET.get('q', '').strip()[:200]
        selected = _parse_validated_filters(request)
        fields = parse_fields_param(request, SEARCH_ITEM_FIELDS)
        limit, offset = parse_pagination(request)
        if offset > 10000:
            raise ApiError('Η παράμετρος offset υπερβαίνει το επιτρεπτό όριο (10000).', 400)
        if not query:
            payload = build_list_payload([], 0, limit, offset)
            payload['selected'] = selected
            payload['filter_options'] = FILTER_OPTIONS
            return api_json_response(payload)
        raw_items, total = _fetch_europeana_page(query, selected, limit, offset)
        fav_map = _favorite_map(request)
        results = [
            project_fields(
                {**it, 'is_favorite': it['record_id'] in fav_map, 'favorite_id': fav_map.get(it['record_id'])},
                fields,
            )
            for it in raw_items
        ]
        payload = build_list_payload(results, total, limit, offset)
        payload['query'] = query
        payload['selected'] = selected
        payload['filter_options'] = FILTER_OPTIONS
        response = api_json_response(payload)
        response['Cache-Control'] = 'no-store' if request.user.is_authenticated else 'public, max-age=60'
        return response



class MapPointsApiView(BaseJsonApiView):
    """Επιστρέφει τεκμήρια ή στοιχεία συλλογής με έγκυρες γεωγραφικές συντεταγμένες."""

    http_method_names: list[str] = ['get', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    cache_control: str = 'public, max-age=300'

    def get(self, request: HttpRequest) -> JsonResponse:
        selected = _parse_validated_filters(request)
        fields = parse_fields_param(request, MAP_POINT_FIELDS)
        rows, offset = _parse_map_window(request)
        col_id = _parse_collection_id_param(request)
        if col_id is not None:
            return _handle_collection_map(request, col_id, selected, rows, offset, fields)
        return _handle_search_map(request, selected, rows, offset, fields)
