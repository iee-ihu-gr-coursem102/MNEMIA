from __future__ import annotations

from django.contrib.auth.views import  LogoutView
from django.urls import URLPattern, path

from . import views

urlpatterns : list[URLPattern] = [
    path('login/', views.MnemiaLoginView.as_view(), name='login'),
    path('register/', views.register, name='register'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
    path('account/', views.profile, name='profile'),
]