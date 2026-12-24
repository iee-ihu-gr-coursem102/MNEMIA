from __future__ import annotations

from django.urls import URLPattern, path

from .views import (
    AccountApiView,
    CollectionDetailApiView,
    CollectionItemDetailApiView,
    CollectionItemListApiView,
    CollectionListApiView,
    ExhibitionListApiView,
    FavoriteDetailApiView,
    FavoriteListApiView,
    LoginApiView,
    LogoutApiView,
    QuizDetailApiView,
    QuizListApiView,
    QuizQuestionDetailApiView,
    QuizQuestionListApiView,
    RegisterApiView,
    RoleApplicationDetailApiView,
    RoleApplicationListApiView,
    SearchApiView,
)

urlpatterns: list[URLPattern] = [
    path('auth/register/', RegisterApiView.as_view(), name='api_auth_register'),
    path('auth/login/', LoginApiView.as_view(), name='api_auth_login'),
    path('auth/logout/', LogoutApiView.as_view(), name='api_auth_logout'),
    path('account/', AccountApiView.as_view(), name='api_account'),
    path('role-applications/', RoleApplicationListApiView.as_view(), name='api_role_application_list'),
    path(
        'role-applications/<int:pk>/',
        RoleApplicationDetailApiView.as_view(),
        name='api_role_application_detail',
    ),
    path('favorites/', FavoriteListApiView.as_view(), name='api_favorite_list'),
    path('favorites/<int:pk>/', FavoriteDetailApiView.as_view(), name='api_favorite_detail'),
    path('collections/', CollectionListApiView.as_view(), name='api_collection_list'),
    path('collections/<int:pk>/', CollectionDetailApiView.as_view(), name='api_collection_detail'),
    path(
        'collections/<int:pk>/items/',
        CollectionItemListApiView.as_view(),
        name='api_collection_item_list',
    ),
    path(
        'collections/<int:pk>/items/<int:item_pk>/',
        CollectionItemDetailApiView.as_view(),
        name='api_collection_item_detail',
    ),
    path('exhibitions/', ExhibitionListApiView.as_view(), name='api_exhibition_list'),
    path('quizzes/', QuizListApiView.as_view(), name='api_quiz_list'),
    path('quizzes/<int:pk>/', QuizDetailApiView.as_view(), name='api_quiz_detail'),
    path(
        'quizzes/<int:pk>/questions/',
        QuizQuestionListApiView.as_view(),
        name='api_quiz_question_list',
    ),
    path(
        'quizzes/<int:pk>/questions/<int:question_pk>/',
        QuizQuestionDetailApiView.as_view(),
        name='api_quiz_question_detail',
    ),
    path('search/', SearchApiView.as_view(), name='api_search'),
]