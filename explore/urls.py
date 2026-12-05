from __future__ import annotations

from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
path('login/', views.MnemiaLoginView.as_view(), name='login'),
path('register/', views.register, name='register'),
path('logout/', LogoutView.as_view(next_page='home'), name='logout'),
path('account/', views.profile, name='profile'),
]