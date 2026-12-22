from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser

from explore.models import Collection, CollectionItem, Favorite
from explore.roles import role_for


def _iso_or_none(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def serialize_account(user: AbstractBaseUser) -> dict[str, Any]:
    return {
        'id': user.pk,
        'username': getattr(user, 'username', ''),
        'email': getattr(user, 'email', ''),
        'first_name': getattr(user, 'first_name', ''),
        'last_name': getattr(user, 'last_name', ''),
        'role': role_for(user),
        'is_staff': bool(getattr(user, 'is_staff', False)),
        'date_joined': _iso_or_none(getattr(user, 'date_joined', None)),
        'last_login': _iso_or_none(getattr(user, 'last_login', None)),
        'permissions': {
            'can_add_favorite': user.is_superuser or user.has_perm('explore.add_favorite'),
            'can_add_collection': user.is_superuser or user.has_perm('explore.add_collection'),
            'can_create_educational': user.is_superuser or user.has_perm('explore.create_educational'),
            'can_publish_exhibition': user.is_superuser or user.has_perm('explore.publish_exhibition'),
        },
    }


def serialize_favorite(fav: Favorite) -> dict[str, Any]:
    return {
        'id': fav.pk,
        'record_id': fav.record_id,
        'title': fav.title,
        'image': fav.image,
        'url': fav.url,
        'provider': fav.provider,
        'created_at': fav.created_at.isoformat(),
    }


def serialize_collection_item(
    item: CollectionItem, metadata: dict[str, str] | None = None
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        'id': item.pk,
        'record_id': item.record_id,
        'title': item.title,
        'url': item.url,
    }
    if metadata is not None:
        payload['metadata'] = metadata
    return payload


def serialize_collection_summary(collection: Collection, detail_url: str) -> dict[str, Any]:
    return {
        'id': collection.pk,
        'title': collection.title,
        'description': collection.description,
        'kind': collection.kind,
        'kind_label': collection.get_kind_display(),
        'is_public': collection.is_public,
        'owner': collection.owner.username,
        'items_count': getattr(collection, 'items_count', collection.items.count()),
        'created_at': collection.created_at.isoformat(),
        'url': detail_url,
    }


def _collection_base_payload(collection: Collection, items_count: int) -> dict[str, Any]:
    return {
        'id': collection.pk,
        'title': collection.title,
        'description': collection.description,
        'kind': collection.kind,
        'kind_label': collection.get_kind_display(),
        'is_public': collection.is_public,
        'owner': collection.owner.username,
        'items_count': items_count,
        'created_at': collection.created_at.isoformat(),
    }


def serialize_collection_detail(
    collection: Collection,
    items: list[dict[str, Any]],
    recommended: list[dict[str, Any]] | None = None,
    is_personalized: bool | None = None,
) -> dict[str, Any]:
    payload = _collection_base_payload(collection, len(items))
    payload['items'] = items
    if recommended is not None:
        payload['recommended_exhibitions'] = recommended
        payload['is_personalized'] = bool(is_personalized)
    return payload