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
from .search import (
    home,
    search,
)

__all__ = [
    'MnemiaLoginView',
    'collection_add_item',
    'collection_create',
    'collection_delete',
    'collection_detail',
    'exhibition_list',
    'profile',
    'register',
    'toggle_favorite',
    'home',
    'search',
]

