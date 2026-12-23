from __future__ import annotations

import json
from typing import Any

from django.contrib.auth.models import Group, User

from explore.api.auth import issue_auth_token

DEFAULT_EMPTY_META: dict[str, str] = {
    'image': '',
    'subject': 'Μη διαθέσιμο',
    'date': 'Μη διαθέσιμη',
    'creator': 'Άγνωστος δημιουργός',
}


def create_user_with_group(
    username: str, group_name: str, password: str = 'test-password-123'
) -> User:
    user = User.objects.create_user(username, password=password)
    user.groups.add(Group.objects.get(name=group_name))
    return user


def bearer_headers(
    token: str, origin: str | None = None, accept: str = 'application/json'
) -> dict[str, str]:
    headers: dict[str, str] = {
        'HTTP_AUTHORIZATION': f'Bearer {token}',
        'HTTP_ACCEPT': accept,
    }
    if origin is not None:
        headers['HTTP_ORIGIN'] = origin
    return headers


def auth_headers(
    user: User, origin: str | None = None, accept: str = 'application/json'
) -> dict[str, str]:
    raw_token, _ = issue_auth_token(user)
    return bearer_headers(raw_token, origin=origin, accept=accept)


def json_payload(data: dict[str, Any]) -> str:
    return json.dumps(data)