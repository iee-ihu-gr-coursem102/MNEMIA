from __future__ import annotations

from .account_views import (
    AccountApiView,
    RoleApplicationDetailApiView,
    RoleApplicationListApiView,
)
from .auth_views import LoginApiView, LogoutApiView, RegisterApiView
from .base import BaseJsonApiView
from .collection_views import (
    CollectionDetailApiView,
    CollectionItemDetailApiView,
    CollectionItemListApiView,
    CollectionListApiView,
    ExhibitionListApiView,
)
from .favorite_views import FavoriteDetailApiView, FavoriteListApiView
from .quiz_views import (
    QuizDetailApiView,
    QuizListApiView,
    QuizQuestionDetailApiView,
    QuizQuestionListApiView,
)
from .search_views import SearchApiView

__all__: list[str] = [
    'AccountApiView',
    'BaseJsonApiView',
    'CollectionDetailApiView',
    'CollectionItemDetailApiView',
    'CollectionItemListApiView',
    'CollectionListApiView',
    'ExhibitionListApiView',
    'FavoriteDetailApiView',
    'FavoriteListApiView',
    'LoginApiView',
    'LogoutApiView',
    'QuizDetailApiView',
    'QuizListApiView',
    'QuizQuestionDetailApiView',
    'QuizQuestionListApiView',
    'RegisterApiView',
    'RoleApplicationDetailApiView',
    'RoleApplicationListApiView',
    'SearchApiView',
]