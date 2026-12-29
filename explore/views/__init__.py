from __future__ import annotations

from .accounts import (
    MnemiaLoginView,
    profile,
    register,
    role_application_create,
    toggle_favorite,
)
from .collections import (
    collection_add_item,
    collection_create,
    collection_delete,
    collection_detail,
    exhibition_list,
)
from .map import cultural_map, map_points
from .quizzes import (
    quiz_add_question,
    quiz_assign_user,
    quiz_create,
    quiz_delete,
    quiz_delete_question,
    quiz_detail,
    quiz_edit_question,
    quiz_generate_questions,
    quiz_regenerate_share_id,
    quiz_submit,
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
    'quiz_add_question',
    'quiz_assign_user',
    'quiz_create',
    'quiz_delete',
    'quiz_delete_question',
    'quiz_detail',
    'quiz_edit_question',
    'quiz_generate_questions',
    'quiz_regenerate_share_id',
    'quiz_submit',
    'register',
    'role_application_create',
    'search',
    'toggle_favorite',
    'cultural_map',
    'map_points',
]