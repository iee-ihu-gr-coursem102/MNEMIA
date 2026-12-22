from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser, User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpRequest, JsonResponse

from explore.models import Collection, Favorite

from .base import BaseJsonApiView
from .serializers import serialize_account
from .utils import ApiError, api_json_response, parse_json_object
from .validators import optional_str, require_str


def _account_counts(user: AbstractBaseUser) -> dict[str, int]:
    return {
        'favorites': Favorite.objects.filter(user=user).count(),
        'collections': Collection.objects.filter(owner=user).count(),
    }


def _validate_profile_update(data: dict[str, Any], user_pk: int) -> tuple[str, str, str]:
    email = require_str(data, 'email', 254).lower()
    first_name = optional_str(data, 'first_name', 150)
    last_name = optional_str(data, 'last_name', 150)
    try:
        validate_email(email)
    except ValidationError as exc:
        raise ApiError('Μη έγκυρη διεύθυνση email.', 400) from exc
    if User.objects.filter(email__iexact=email).exclude(pk=user_pk).exists():
        raise ApiError('Το email χρησιμοποιείται ήδη από άλλον λογαριασμό.', 409)
    return email, first_name, last_name


class AccountApiView(BaseJsonApiView):
    """Ανάκτηση και πλήρης ενημέρωση προφίλ αυθεντικοποιημένου χρήστη (Sprint 2)."""

    http_method_names: list[str] = ['get', 'put', 'head', 'options']

    def get(self, request: HttpRequest) -> JsonResponse:
        payload = {
            'user': serialize_account(request.user),
            'counts': _account_counts(request.user),
        }
        return api_json_response(payload)

    def put(self, request: HttpRequest) -> JsonResponse:
        data = parse_json_object(request)
        user = User.objects.get(pk=request.user.pk)
        email, first_name, last_name = _validate_profile_update(data, user.pk)
        user.email = email
        user.first_name = first_name
        user.last_name = last_name
        user.save(update_fields=['email', 'first_name', 'last_name'])
        return api_json_response({'message': 'Το προφίλ ενημερώθηκε.', 'user': serialize_account(user)})