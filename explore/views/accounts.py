from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render


from explore.forms import LoginForm, RegisterForm
from explore.models import Collection, Favorite, Quiz, QuizAssignment, RoleApplication
from explore.roles import get_user_primary_role



class MnemiaLoginView(LoginView):
    template_name = 'explore/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect('profile')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save(commit=False)
        user.email = form.cleaned_data['email']
        with transaction.atomic():
            user.save()
            member_group, _ = Group.objects.get_or_create(name='Member')
            user.groups.add(member_group)
        login(request, user)
        messages.success(request, 'Καλώς ήρθες στο MNEMIA!')
        return redirect('profile')
    return render(request, 'explore/register.html', {'form': form})


@login_required
def profile(request: HttpRequest) -> HttpResponse:
    context = {
        'favorites': Favorite.objects.filter(user=request.user),
        'role': get_user_primary_role(request.user),
        'collections': Collection.objects.filter(owner=request.user),
        'quizzes': Quiz.objects.filter(owner=request.user),
        'role_applications': RoleApplication.objects.filter(user=request.user),
        'assigned_quizzes': QuizAssignment.objects.filter(user=request.user).select_related(
            'quiz', 'quiz__owner'
        ),
    }
    return render(request, 'explore/profile.html', context)