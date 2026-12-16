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
from .quizzes import (
    quiz_add_question,
    quiz_create,
    quiz_delete,
    quiz_delete_question,
    quiz_detail,
    quiz_edit_question,
)

__all__ = [
    'MnemiaLoginView',
    'collection_add_item',
    'collection_create',
    'collection_delete',
    'collection_detail',
    'exhibition_list',
    'profile',
    'quiz_add_question',
    'quiz_create',
    'quiz_delete',
    'quiz_delete_question',
    'quiz_detail',
    'quiz_edit_question',
    'register',
    'toggle_favorite',
]
