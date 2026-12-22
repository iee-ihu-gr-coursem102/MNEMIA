from __future__ import annotations

from typing import Any

import requests
from django.http import HttpRequest, JsonResponse

from explore.models import Favorite
from explore.services import EuropeanaClient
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