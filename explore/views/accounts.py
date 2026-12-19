from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from explore.forms import LoginForm, RegisterForm, RoleApplicationForm
from explore.models import Collection, Favorite, Quiz, QuizAssignment, RoleApplication
from explore.roles import role_for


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
        'role': role_for(request.user),
        'collections': Collection.objects.filter(owner=request.user),
        'quizzes': Quiz.objects.filter(owner=request.user),
        'role_applications': RoleApplication.objects.filter(user=request.user),
        'assigned_quizzes': QuizAssignment.objects.filter(user=request.user).select_related(
            'quiz', 'quiz__owner'
        ),
    }
    return render(request, 'explore/profile.html', context)


def _create_favorite(request: HttpRequest, record_id: str) -> None:
    image = request.POST.get('image', '')[:2000]
    Favorite.objects.create(
        user=request.user,
        record_id=record_id,
        title=request.POST.get('title', '')[:500].strip() or 'Χωρίς τίτλο',
        image=image if image.startswith('https://') else '',
        url=f'https://www.europeana.eu/item{record_id}',
        provider=request.POST.get('provider', '')[:300],
    )


def _is_ajax(request: HttpRequest) -> bool:
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def _safe_next_redirect(request: HttpRequest) -> HttpResponse:
    next_url = request.POST.get('next', '')
    is_safe = bool(next_url) and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return redirect(next_url) if is_safe else redirect('profile')


def _toggle_favorite_state(request: HttpRequest, record_id: str) -> tuple[bool, str]:
    if existing := Favorite.objects.filter(user=request.user, record_id=record_id).first():
        existing.delete()
        return False, 'Το έκθεμα αφαιρέθηκε από τα αγαπημένα.'
    _create_favorite(request, record_id)
    return True, 'Το έκθεμα αποθηκεύτηκε στα αγαπημένα!'


@login_required
@require_POST
def toggle_favorite(request: HttpRequest) -> HttpResponse:
    if not request.user.has_perm('explore.add_favorite'):
        raise PermissionDenied
    record_id = request.POST.get('record_id', '').strip()
    if not record_id or len(record_id) > 512 or not record_id.startswith('/'):
        if _is_ajax(request):
            return JsonResponse({'error': 'Μη έγκυρο έκθεμα.'}, status=400)
        messages.error(request, 'Μη έγκυρο έκθεμα.')
        return redirect('search')
    is_favorite, msg = _toggle_favorite_state(request, record_id)
    if _is_ajax(request):
        return JsonResponse({'is_favorite': is_favorite, 'message': msg})
    messages.success(request, msg)
    return _safe_next_redirect(request)


@login_required
def role_application_create(request: HttpRequest) -> HttpResponse:
    existing = RoleApplication.objects.filter(user=request.user, status='pending')
    form = RoleApplicationForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        role = form.cleaned_data['requested_role']
        if request.user.is_superuser or request.user.groups.filter(name=role).exists():
            form.add_error('requested_role', 'Έχεις ήδη αυτόν τον ρόλο.')
        elif existing.filter(requested_role=role).exists():
            form.add_error('requested_role', 'Υπάρχει ήδη εκκρεμής αίτηση για αυτόν τον ρόλο.')
        else:
            application = form.save(commit=False)
            application.user = request.user
            application.save()
            messages.success(request, 'Η αίτησή σου υποβλήθηκε και αναμένει έλεγχο.')
            return redirect('profile')
    return render(request, 'explore/role_application.html', {'form': form})