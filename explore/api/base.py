from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse, HttpResponseBase, JsonResponse
from django.utils.cache import patch_vary_headers
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from .auth import resolve_bearer_user
from .utils import ApiError, api_json_response, check_accept_header

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class BaseJsonApiView(View):
    """Stateless βασική κλάση REST API με Bearer auth, RBAC, CORS και Allow/Cache-Control."""

    http_method_names: list[str] = ['get', 'head', 'options']
    public_methods: tuple[str, ...] = ('OPTIONS',)
    optional_auth_methods: tuple[str, ...] = ()
    required_permissions: dict[str, tuple[str, ...]] = {}
    cache_control: str = 'no-store'
    allowed_request_headers: str = 'Authorization, Content-Type, Accept'

    def _apply_cors_headers(
        self, request: HttpRequest, response: HttpResponseBase
    ) -> HttpResponseBase:
        allowed: list[str] = getattr(settings, 'MNEMIA_API_CORS_ORIGINS', [])
        origin = request.headers.get('Origin', '')
        if '*' in allowed:
            response['Access-Control-Allow-Origin'] = '*'
        elif origin and origin in allowed:
            response['Access-Control-Allow-Origin'] = origin
            patch_vary_headers(response, ('Origin',))
        response['Access-Control-Allow-Methods'] = ', '.join(self._allowed_methods())
        response['Access-Control-Allow-Headers'] = self.allowed_request_headers
        response['Access-Control-Expose-Headers'] = 'Location'
        return response

    def _enforce_auth_and_perms(self, request: HttpRequest, method: str) -> None:
        if method in self.public_methods:
            if method in self.optional_auth_methods and (user := resolve_bearer_user(request)):
                request.user = user
            return
        user = resolve_bearer_user(request)
        if user is None:
            raise ApiError('Απαιτείται έγκυρο Bearer token στην επικεφαλίδα Authorization.', 401)
        request.user = user
        perms = self.required_permissions.get(method.lower(), ())
        if perms and not (user.is_superuser or user.has_perms(perms)):
            raise ApiError('Δεν διαθέτετε τα απαιτούμενα δικαιώματα.', 403)

    def _handle_request(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponseBase:
        method = (request.method or '').upper()
        if method == 'OPTIONS':
            return self.options(request, *args, **kwargs)
        if method.lower() not in self.http_method_names:
            return self.http_method_not_allowed(request, *args, **kwargs)
        check_accept_header(request)
        self._enforce_auth_and_perms(request, method)
        return super().dispatch(request, *args, **kwargs)

    def _finalize_response(
        self, request: HttpRequest, response: HttpResponseBase
    ) -> HttpResponseBase:
        if response.status_code == 401:
            response['WWW-Authenticate'] = 'Bearer'
        if 'Cache-Control' not in response:
            is_safe = (request.method or '').upper() in ('GET', 'HEAD', 'OPTIONS')
            response['Cache-Control'] = (
                self.cache_control if (is_safe and response.status_code < 400) else 'no-store'
            )
        return self._apply_cors_headers(request, response)

    def dispatch(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponseBase:
        request.user = AnonymousUser()
        try:
            response = self._handle_request(request, *args, **kwargs)
        except ApiError as exc:
            response = api_json_response(exc.to_payload(), status=exc.status)
        except IntegrityError:
            response = api_json_response({'error': 'Σύγκρουση με υπάρχουσα εγγραφή.'}, status=409)
        except Exception:
            logger.exception('Μη αναμενόμενο σφάλμα στο REST API.')
            response = api_json_response({'error': 'Εσωτερικό σφάλμα διακομιστή.'}, status=500)
        return self._finalize_response(request, response)

    def options(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        response = HttpResponse(status=204)
        response['Allow'] = ', '.join(self._allowed_methods())
        return response

    def http_method_not_allowed(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> JsonResponse:
        response = api_json_response({'error': 'Μη επιτρεπτή μέθοδος HTTP.'}, status=405)
        response['Allow'] = ', '.join(self._allowed_methods())
        return response