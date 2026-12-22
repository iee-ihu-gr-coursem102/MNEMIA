from __future__ import annotations

import json
from typing import Any

from django.conf import settings
from django.http import HttpRequest, JsonResponse


class ApiError(Exception):
    """Εξαίρεση HTTP/REST που μετατρέπεται σε JSON απόκριση σφάλματος."""

    def __init__(
        self, message: str, status: int = 400, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(message)
        self.message: str = message
        self.status: int = status
        self.details: dict[str, Any] | None = details

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {'error': self.message}
        if self.details:
            payload['details'] = self.details
        return payload


def api_json_response(
    payload: Any,
    status: int = 200,
    headers: dict[str, str] | None = None,
) -> JsonResponse:
    response = JsonResponse(
        payload,
        status=status,
        safe=isinstance(payload, dict),
        json_dumps_params={'ensure_ascii': False},
    )
    for key, value in (headers or {}).items():
        response[key] = value
    return response


def check_accept_header(request: HttpRequest) -> None:
    accept = request.headers.get('Accept', '').strip()
    if not accept:
        return
    ranges = [part.split(';', 1)[0].strip().lower() for part in accept.split(',')]
    if not any(item in ('application/json', 'application/*', '*/*') for item in ranges):
        raise ApiError('Μη αποδεκτός τύπος απόκρισης. Ζητήστε application/json.', 406)


def check_json_content_type(request: HttpRequest, allow_empty: bool = False) -> None:
    if allow_empty and not request.body:
        return
    if request.content_type.lower() != 'application/json':
        raise ApiError('Απαιτείται επικεφαλίδα Content-Type: application/json.', 415)


def parse_json_object(request: HttpRequest, allow_empty: bool = False) -> dict[str, Any]:
    check_json_content_type(request, allow_empty=allow_empty)
    if allow_empty and not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError('Μη έγκυρη σύνταξη JSON στο σώμα του αιτήματος.', 400) from exc
    if not isinstance(payload, dict):
        raise ApiError('Το σώμα JSON πρέπει να είναι αντικείμενο (object).', 400)
    return payload


def _parse_int_param(raw: str | None, default: int, name: str, minimum: int) -> int:
    if raw is None or raw == '':
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ApiError(f'Η παράμετρος "{name}" πρέπει να είναι ακέραιος.', 400) from exc
    if value < minimum:
        raise ApiError(f'Η παράμετρος "{name}" πρέπει να είναι >= {minimum}.', 400)
    return value


def parse_pagination(request: HttpRequest) -> tuple[int, int]:
    default_limit = int(getattr(settings, 'MNEMIA_API_DEFAULT_LIMIT', 20))
    max_limit = int(getattr(settings, 'MNEMIA_API_MAX_LIMIT', 100))
    limit = _parse_int_param(request.GET.get('limit'), default_limit, 'limit', 1)
    offset = _parse_int_param(request.GET.get('offset'), 0, 'offset', 0)
    return min(limit, max_limit), offset


def parse_sort_param(request: HttpRequest, allowed: set[str], default: str) -> str:
    raw = request.GET.get('sort', '').strip()
    if not raw:
        return default
    field = raw[1:] if raw.startswith('-') else raw
    if field not in allowed:
        raise ApiError(f'Μη επιτρεπτό πεδίο ταξινόμησης: {field}.', 400)
    return raw


def parse_fields_param(request: HttpRequest, allowed: set[str]) -> set[str] | None:
    raw = request.GET.get('fields', '').strip()
    if not raw:
        return None
    requested = {part.strip() for part in raw.split(',') if part.strip()}
    invalid = requested - allowed
    if invalid:
        raise ApiError(f'Μη επιτρεπτά πεδία στο fields: {", ".join(sorted(invalid))}.', 400)
    return requested or None


def project_fields(item: dict[str, Any], fields: set[str] | None) -> dict[str, Any]:
    if not fields:
        return item
    return {key: value for key, value in item.items() if key in fields}


def build_list_payload(
    items: list[dict[str, Any]], total: int, limit: int, offset: int
) -> dict[str, Any]:
    return {'count': total, 'limit': limit, 'offset': offset, 'results': items}