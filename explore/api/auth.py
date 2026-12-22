from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.http import HttpRequest
from django.utils import timezone

from explore.models import AuthToken


def get_token_ttl() -> int:
    return int(getattr(settings, 'MNEMIA_API_TOKEN_TTL_SECONDS', 3600))


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def extract_bearer_token(request: HttpRequest) -> str | None:
    header = request.headers.get('Authorization', '').strip()
    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != 'bearer':
        return None
    return parts[1]


def issue_auth_token(user: AbstractBaseUser, ttl_seconds: int | None = None) -> tuple[str, int]:
    now = timezone.now()
    ttl = ttl_seconds if ttl_seconds is not None else get_token_ttl()
    AuthToken.objects.filter(user=user, expires_at__lte=now).delete()
    raw_token = secrets.token_hex(32)
    AuthToken.objects.create(
        user=user,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(seconds=ttl),
    )
    return raw_token, ttl


def resolve_bearer_user(request: HttpRequest) -> AbstractBaseUser | None:
    raw_token = extract_bearer_token(request)
    if not raw_token:
        return None
    token = (
        AuthToken.objects.select_related('user')
        .filter(token_hash=hash_token(raw_token), expires_at__gt=timezone.now())
        .first()
    )
    if token is None or not token.user.is_active:
        return None
    return token.user


def revoke_bearer_token(request: HttpRequest) -> bool:
    raw_token = extract_bearer_token(request)
    if not raw_token:
        return False
    deleted, _ = AuthToken.objects.filter(token_hash=hash_token(raw_token)).delete()
    return deleted > 0