"""URL configuration for config project."""
from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import URLPattern, URLResolver, include, path
from django.views.defaults import page_not_found, server_error

admin.site.site_header = 'Διαχείριση MNEMIA'
admin.site.site_title = 'MNEMIA Admin'
admin.site.index_title = 'Κέντρο Διαχείρισης MNEMIA'


def api_aware_404(request: HttpRequest, exception: Exception) -> HttpResponse:
    if request.path.startswith('/api/'):
        return JsonResponse(
            {'error': 'Ο ζητούμενος πόρος δεν βρέθηκε.'},
            status=404,
            json_dumps_params={'ensure_ascii': False},
        )
    return page_not_found(request, exception)


def api_aware_500(request: HttpRequest) -> HttpResponse:
    if request.path.startswith('/api/'):
        return JsonResponse(
            {'error': 'Εσωτερικό σφάλμα διακομιστή.'},
            status=500,
            json_dumps_params={'ensure_ascii': False},
        )
    return server_error(request)


handler404 = api_aware_404
handler500 = api_aware_500

urlpatterns: list[URLPattern | URLResolver] = [
    path('admin/', admin.site.urls),
    path('', include('explore.urls')),
]