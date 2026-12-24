from __future__ import annotations

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views import View


def _deprecated_api_response(target: str) -> JsonResponse:
    return JsonResponse(
        {'error': f'Το παλαιό endpoint καταργήθηκε. Χρησιμοποιήστε το {target}.'},
        status=410,
        json_dumps_params={'ensure_ascii': False},
    )


class MnemiaLoginView(View):
    """Αποδίδει το κέλυφος HTML σύνδεσης· το POST εκτελείται μέσω /api/v1/auth/login/."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, 'explore/login.html')

    def post(self, request: HttpRequest) -> JsonResponse:
        return _deprecated_api_response('/api/v1/auth/login/')


def register(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        return _deprecated_api_response('/api/v1/auth/register/')
    return render(request, 'explore/register.html')


def profile(request: HttpRequest) -> HttpResponse:
    return render(request, 'explore/profile.html')


def toggle_favorite(request: HttpRequest) -> HttpResponse:
    return _deprecated_api_response('/api/v1/favorites/')


def role_application_create(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        return _deprecated_api_response('/api/v1/role-applications/')
    return render(request, 'explore/role_application.html')