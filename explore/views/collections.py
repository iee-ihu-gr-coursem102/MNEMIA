from __future__ import annotations

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render


def _deprecated_api_response() -> JsonResponse:
    return JsonResponse(
        {'error': 'Το παλαιό endpoint καταργήθηκε. Χρησιμοποιήστε το /api/v1/collections/.'},
        status=410,
        json_dumps_params={'ensure_ascii': False},
    )


def collection_create(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        'explore/editor.html',
        {'heading': 'Νέα συλλογή ή δημόσια έκθεση', 'editor_mode': 'collection_create'},
    )


def collection_detail(request: HttpRequest, pk: int) -> HttpResponse:
    return render(request, 'explore/collection_detail.html', {'collection_pk': pk})


def collection_add_item(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response()


def collection_delete(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response()


def exhibition_list(request: HttpRequest) -> HttpResponse:
    return render(request, 'explore/exhibitions.html')