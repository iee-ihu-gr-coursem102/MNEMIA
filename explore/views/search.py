from __future__ import annotations

from urllib.parse import urlencode

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from explore.models import Favorite
from explore.services import EuropeanaClient

PAGE_SIZE: int = 12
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


def home(request: HttpRequest) -> HttpResponse:
    return render(request, 'explore/home.html')


def _parse_search_params(request: HttpRequest) -> tuple[str, dict[str, str], int]:
    query = request.GET.get('q', '').strip()[:200]
    selected = {k: request.GET.get(k, '').strip() for k in FILTER_OPTIONS}
    selected['provider'] = request.GET.get('provider', '').strip()[:100]
    for key, options in FILTER_OPTIONS.items():
        if selected[key] not in dict(options):
            selected[key] = ''
    try:
        page = max(1, min(int(request.GET.get('page', '1')), 1000))
    except (TypeError, ValueError):
        page = 1
    return query, selected, page


def _page_link(base_params: dict[str, str], number: int) -> str:
    return '?' + urlencode({**base_params, 'page': number})


def _user_favorite_ids(request: HttpRequest) -> set[str]:
    if not request.user.is_authenticated:
        return set()
    return set(
        Favorite.objects.filter(user=request.user).values_list('record_id', flat=True)
    )


def search(request: HttpRequest) -> HttpResponse:
    query, selected, page = _parse_search_params(request)
    results, total, error = (
        EuropeanaClient().search_items(query, selected, page, PAGE_SIZE)
        if query
        else ([], 0, None)
    )
    fav_ids = _user_favorite_ids(request)
    for item in results:
        item['is_favorite'] = item['record_id'] in fav_ids
    base = {'q': query, **{k: v for k, v in selected.items() if v}}
    context = {
        'query': query, 'results': results, 'error': error, 'total_results': total,
        'favorite_ids': fav_ids, 'selected': selected, 'filter_options': FILTER_OPTIONS,
        'page': page, 'has_previous': page > 1, 'has_next': not error and page * PAGE_SIZE < total,
        'previous_url': _page_link(base, page - 1), 'next_url': _page_link(base, page + 1),
        'active_filters': any(selected.values()),
    }
    return render(request, 'explore/search.html', context)