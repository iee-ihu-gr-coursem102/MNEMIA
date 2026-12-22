from __future__ import annotations

from .accounts import (
    MnemiaLoginView,
    profile,
    register,
    toggle_favorite,
)
from .collections import (
    collection_add_item,
    collection_create,
    collection_delete,
    collection_detail,
    exhibition_list,
)
from .search import home, search

__all__: list[str] = [
    'MnemiaLoginView',
    'collection_add_item',
    'collection_create',
    'collection_delete',
    'collection_detail',
    'exhibition_list',
    'home',
    'profile',
    'register',
    'search',
    'toggle_favorite',
]