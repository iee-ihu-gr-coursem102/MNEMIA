from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.http import HttpRequest

from .utils import ApiError


def require_str(data: dict[str, Any], key: str, max_len: int) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_len:
        raise ApiError(f'Μη έγκυρο υποχρεωτικό πεδίο: {key}.', 400)
    return value.strip()


def optional_str(data: dict[str, Any], key: str, max_len: int, default: str = '') -> str:
    if key not in data or data[key] is None:
        return default
    value = data[key]
    if not isinstance(value, str) or len(value.strip()) > max_len:
        raise ApiError(f'Μη έγκυρο πεδίο: {key}.', 400)
    return value.strip()


def require_bool(data: dict[str, Any], key: str) -> bool:
    value = data.get(key)
    if not isinstance(value, bool):
        raise ApiError(f'Το πεδίο "{key}" πρέπει να είναι boolean (true/false).', 400)
    return value


def optional_bool(data: dict[str, Any], key: str, default: bool = False) -> bool:
    if key not in data:
        return default
    return require_bool(data, key)


def require_int_range(
    data: dict[str, Any], key: str, minimum: int, maximum: int, default: int | None = None
) -> int:
    if key not in data and default is not None:
        return default
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(f'Το πεδίο "{key}" πρέπει να είναι ακέραιος.', 400)
    if not (minimum <= value <= maximum):
        raise ApiError(f'Το πεδίο "{key}" πρέπει να βρίσκεται στο [{minimum}, {maximum}].', 400)
    return value


def require_choice(data: dict[str, Any], key: str, allowed: set[str]) -> str:
    value = data.get(key)
    if not isinstance(value, str) or value.strip() not in allowed:
        raise ApiError(f'Μη επιτρεπτή τιμή για το πεδίο: {key}.', 400)
    return value.strip()


def validate_record_id(data: dict[str, Any], required: bool = True) -> str:
    raw = require_str(data, 'record_id', 512) if required else optional_str(data, 'record_id', 512)
    if raw and not raw.startswith('/'):
        raise ApiError('Το Europeana record_id πρέπει να ξεκινά με "/".', 400)
    return raw


def validate_https_url(data: dict[str, Any], key: str, max_len: int = 2000) -> str:
    url = optional_str(data, key, max_len)
    if url and not url.startswith('https://'):
        raise ApiError(f'Το πεδίο "{key}" πρέπει να είναι έγκυρο URL HTTPS.', 400)
    return url


def parse_bool_param(request: HttpRequest, key: str) -> bool | None:
    raw = request.GET.get(key)
    if raw is None or raw.strip() == '':
        return None
    normalized = raw.strip().lower()
    if normalized in ('true', '1'):
        return True
    if normalized in ('false', '0'):
        return False
    raise ApiError(f'Η παράμετρος "{key}" δέχεται μόνο true/false.', 400)


def is_owner_or_admin(user: AbstractBaseUser | AnonymousUser, owner_id: int) -> bool:
    return bool(user.is_authenticated and (user.is_superuser or user.pk == owner_id))


def require_owner_or_admin(
    user: AbstractBaseUser | AnonymousUser, owner_id: int, msg: str = 'Απαγορεύεται η πρόσβαση.'
) -> None:
    if not is_owner_or_admin(user, owner_id):
        raise ApiError(msg, 403)