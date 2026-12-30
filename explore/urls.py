from __future__ import annotations

from django.contrib.auth.views import LogoutView
from django.urls import URLPattern, URLResolver, include, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path('', views.home, name='home'),
    path('search/', views.search, name='search'),
    path('api/v1/', include('explore.api.urls')),
    path('account/role-application/', views.role_application_create, name='role_application'),
    path('collections/new/', views.collection_create, name='collection_create'),
    path('collections/<int:pk>/', views.collection_detail, name='collection_detail'),
    path('collections/<int:pk>/add/', views.collection_add_item, name='collection_add_item'),
    path('collections/<int:pk>/delete/', views.collection_delete, name='collection_delete'),
    path('exhibitions/', views.exhibition_list, name='exhibition_list'),
    path('quizzes/new/', views.quiz_create, name='quiz_create'),
    path('quizzes/<int:pk>/', views.quiz_detail, name='quiz_detail'),
    path('quizzes/<int:pk>/questions/', views.quiz_add_question, name='quiz_add_question'),
    path(
        'quizzes/<int:pk>/questions/<int:question_pk>/edit/',
        views.quiz_edit_question,
        name='quiz_edit_question',
    ),
    path(
        'quizzes/<int:pk>/questions/<int:question_pk>/delete/',
        views.quiz_delete_question,
        name='quiz_delete_question',
    ),
    path(
        'quizzes/<int:pk>/generate/',
        views.quiz_generate_questions,
        name='quiz_generate_questions',
    ),
    path('quizzes/<int:pk>/delete/', views.quiz_delete, name='quiz_delete'),
    path('quizzes/<int:pk>/assign/', views.quiz_assign_user, name='quiz_assign_user'),
    path('quizzes/<int:pk>/submit/', views.quiz_submit, name='quiz_submit'),
    path(
        'quizzes/<int:pk>/share/regenerate/',
        views.quiz_regenerate_share_id,
        name='quiz_regenerate_share_id',
    ),
    path('login/', views.MnemiaLoginView.as_view(), name='login'),
    path('register/', views.register, name='register'),
    path('logout/', LogoutView.as_view(next_page='home'), name='logout'),
    path('account/', views.profile, name='profile'),
    path('favorites/toggle/', views.toggle_favorite, name='toggle_favorite'),
    path('map/', views.cultural_map, name='cultural_map'),
    path('map/points/', views.map_points, name='map_points'),
]