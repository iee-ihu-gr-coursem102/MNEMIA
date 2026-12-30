from __future__ import annotations

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render


def cultural_map(request: HttpRequest) -> HttpResponse:
    return render(request, 'explore/map.html')


def map_points(request: HttpRequest) -> JsonResponse:
    return JsonResponse(
        {'error': 'Το παλαιό endpoint καταργήθηκε. Χρησιμοποιήστε το /api/v1/map/points/.'},
        status=410,
        json_dumps_params={'ensure_ascii': False},
    )