from __future__ import annotations

from typing import Any

from django.contrib.auth import authenticate
from django.contrib.auth.models import AbstractBaseUser, Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse

from explore.roles import role_for

from .auth import issue_auth_token, revoke_bearer_token
from .base import BaseJsonApiView
from .utils import ApiError, api_json_response, parse_json_object


def _serialize_user_auth(user: AbstractBaseUser) -> dict[str, Any]:
    return {
        'id': user.pk,
        'username': getattr(user, 'username', ''),
        'email': getattr(user, 'email', ''),
        'role': role_for(user),
    }


def _require_text(data: dict[str, Any], key: str, max_len: int) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_len:
        raise ApiError(f'Μη έγκυρο πεδίο: {key}.', 400)
    return value.strip()


def _validate_registration_payload(data: dict[str, Any]) -> tuple[str, str, str, str]:
    username = _require_text(data, 'username', 150)
    email = _require_text(data, 'email', 254).lower()
    raw_password = data.get('password')
    if not isinstance(raw_password, str) or not raw_password:
        raise ApiError('Μη έγκυρο πεδίο: password.', 400)
    first_name = data.get('first_name', '')
    if not isinstance(first_name, str) or len(first_name.strip()) > 150:
        raise ApiError('Μη έγκυρο πεδίο: first_name.', 400)
    try:
        validate_email(email)
        validate_password(raw_password, user=User(username=username, email=email))
    except ValidationError as exc:
        raise ApiError('Αποτυχία ελέγχου εγκυρότητας.', 400, {'messages': exc.messages}) from exc
    return username, email, raw_password, first_name.strip()


class RegisterApiView(BaseJsonApiView):
    """Εγγραφή νέου χρήστη (ρόλος Member) και έκδοση αρχικού Bearer token."""

    http_method_names: list[str] = ['post', 'options']
    public_methods: tuple[str, ...] = ('POST', 'OPTIONS')

    def post(self, request: HttpRequest) -> JsonResponse:
        username, email, password, first_name = _validate_registration_payload(
            parse_json_object(request)
        )
        if User.objects.filter(username__iexact=username).exists():
            raise ApiError('Το όνομα χρήστη χρησιμοποιείται ήδη.', 409)
        if User.objects.filter(email__iexact=email).exists():
            raise ApiError('Αυτό το email χρησιμοποιείται ήδη.', 409)
        with transaction.atomic():
            user = User.objects.create_user(
                username=username, email=email, password=password, first_name=first_name
            )
            if member_group := Group.objects.filter(name='Member').first():
                user.groups.add(member_group)
            token, ttl = issue_auth_token(user)
        payload = {
            'access_token': token,
            'token_type': 'Bearer',
            'expires_in': ttl,
            'user': _serialize_user_auth(user),
        }
        return api_json_response(payload, status=201, headers={'Location': '/api/v1/account/'})


class LoginApiView(BaseJsonApiView):
    """Επαλήθευση διαπιστευτηρίων και έκδοση Bearer token (stateless)."""

    http_method_names: list[str] = ['post', 'options']
    public_methods: tuple[str, ...] = ('POST', 'OPTIONS')

    def post(self, request: HttpRequest) -> JsonResponse:
        data = parse_json_object(request)
        username = _require_text(data, 'username', 150)
        password = data.get('password')
        if not isinstance(password, str) or not password:
            raise ApiError('Μη έγκυρο πεδίο: password.', 400)
        user = authenticate(request, username=username, password=password)
        if user is None or not user.is_active:
            raise ApiError('Λανθασμένα στοιχεία σύνδεσης.', 401)
        token, ttl = issue_auth_token(user)
        payload = {
            'access_token': token,
            'token_type': 'Bearer',
            'expires_in': ttl,
            'user': _serialize_user_auth(user),
        }
        return api_json_response(payload, status=200)


class LogoutApiView(BaseJsonApiView):
    """Ανάκληση του ενεργού Bearer token."""

    http_method_names: list[str] = ['post', 'options']
    public_methods: tuple[str, ...] = ('OPTIONS',)

    def post(self, request: HttpRequest) -> HttpResponse:
        revoke_bearer_token(request)
        return HttpResponse(status=204)