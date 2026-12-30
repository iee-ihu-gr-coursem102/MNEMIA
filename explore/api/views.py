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
    QuizAssignmentDetailApiView,
    QuizAssignmentListApiView,
    QuizAttemptListApiView,
    QuizDetailApiView,
    QuizListApiView,
    QuizQuestionDetailApiView,
    QuizQuestionGenerateApiView,
    QuizQuestionListApiView,
    QuizShareApiView,
    QuizShareRegenerateApiView,
)
from .search_views import MapPointsApiView,SearchApiView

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
    'QuizAssignmentDetailApiView',
    'QuizAssignmentListApiView',
    'QuizAttemptListApiView',
    'QuizDetailApiView',
    'QuizListApiView',
    'QuizQuestionDetailApiView',
    'QuizQuestionGenerateApiView',
    'QuizQuestionListApiView',
    'QuizShareApiView',
    'QuizShareRegenerateApiView',
    'RegisterApiView',
    'RoleApplicationDetailApiView',
    'RoleApplicationListApiView',
    'SearchApiView',
     'MapPointsApiView',
]