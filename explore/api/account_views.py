from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser, User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse

from explore.forms import RoleApplicationForm
from explore.models import Collection, Favorite, Quiz, QuizAssignment, RoleApplication

from .base import BaseJsonApiView
from .serializers import (
    serialize_account,
    serialize_quiz_summary,
    serialize_role_application,
)
from .utils import (
    ApiError,
    api_json_response,
    build_list_payload,
    parse_fields_param,
    parse_json_object,
    parse_pagination,
    parse_sort_param,
    project_fields,
)
from .validators import optional_str, require_owner_or_admin, require_str

ROLE_APP_SORT_FIELDS: set[str] = {'created_at', 'status', 'requested_role'}
ROLE_APP_FIELDS: set[str] = {
    'id', 'requested_role', 'full_name', 'organization', 'explanation',
    'status', 'status_label', 'review_note', 'has_document', 'created_at', 'reviewed_at',
}
ROLE_APP_STATUSES: set[str] = {key for key, _ in RoleApplication.STATUS_CHOICES}


def _account_counts(user: AbstractBaseUser) -> dict[str, int]:
    return {
        'favorites': Favorite.objects.filter(user=user).count(),
        'collections': Collection.objects.filter(owner=user).count(),
        'quizzes': Quiz.objects.filter(owner=user).count(),
        'assigned_quizzes': QuizAssignment.objects.filter(user=user).count(),
        'role_applications': RoleApplication.objects.filter(user=user).count(),
    }


def _serialize_assigned_quiz(request: HttpRequest, item: QuizAssignment) -> dict[str, Any]:
    detail_url = request.build_absolute_uri(reverse('api_quiz_detail', args=[item.quiz_id]))
    payload = serialize_quiz_summary(item.quiz, detail_url, include_private=False)
    payload['quiz_id'] = item.quiz_id
    payload['assigned_at'] = item.assigned_at.isoformat()
    return payload


def _assigned_quiz_summaries(request: HttpRequest) -> list[dict[str, Any]]:
    qs = (
        QuizAssignment.objects.filter(user=request.user)
        .select_related('quiz', 'quiz__owner')
        .annotate(q_count=Count('quiz__questions', distinct=True))
        .order_by('-assigned_at', 'id')
    )
    rows: list[dict[str, Any]] = []
    for item in qs:
        setattr(item.quiz, 'questions_count', int(item.q_count))
        rows.append(_serialize_assigned_quiz(request, item))
    return rows


def _validate_profile_update(data: dict[str, Any], user_pk: int) -> tuple[str, str, str]:
    email = require_str(data, 'email', 254).lower()
    first_name = optional_str(data, 'first_name', 150)
    last_name = optional_str(data, 'last_name', 150)
    try:
        validate_email(email)
    except ValidationError as exc:
        raise ApiError('Μη έγκυρη διεύθυνση email.', 400) from exc
    if User.objects.filter(email__iexact=email).exclude(pk=user_pk).exists():
        raise ApiError('Το email χρησιμοποιείται ήδη από άλλον λογαριασμό.', 409)
    return email, first_name, last_name


def _check_role_application_conflicts(user: AbstractBaseUser, role: str) -> None:
    if user.is_superuser or user.groups.filter(name=role).exists():
        raise ApiError('Διαθέτετε ήδη αυτόν τον ρόλο.', 409)
    if RoleApplication.objects.filter(user=user, requested_role=role, status='pending').exists():
        raise ApiError('Υπάρχει ήδη εκκρεμής αίτηση για αυτόν τον ρόλο.', 409)


def _filtered_role_apps(request: HttpRequest) -> QuerySet[RoleApplication]:
    scope = request.GET.get('scope', 'mine').strip().lower()
    if scope == 'all':
        if not request.user.is_superuser:
            raise ApiError('Απαιτούνται δικαιώματα διαχειριστή.', 403)
        qs = RoleApplication.objects.all()
    elif scope == 'mine':
        qs = RoleApplication.objects.filter(user=request.user)
    else:
        raise ApiError('Μη έγκυρη τιμή για scope (mine|all).', 400)
    if status_val := request.GET.get('status', '').strip():
        if status_val not in ROLE_APP_STATUSES:
            raise ApiError('Μη έγκυρη τιμή για status.', 400)
        qs = qs.filter(status=status_val)
    return qs


def _create_role_application(request: HttpRequest) -> RoleApplication:
    if request.content_type.lower() != 'multipart/form-data':
        raise ApiError('Απαιτείται multipart/form-data για την υποβολή εγγράφου.', 415)
    form = RoleApplicationForm(request.POST, request.FILES)
    if not form.is_valid():
        details = {field: list(errs) for field, errs in form.errors.items()}
        raise ApiError('Μη έγκυρα στοιχεία αίτησης ρόλου.', 400, {'fields': details})
    _check_role_application_conflicts(request.user, form.cleaned_data['requested_role'])
    application: RoleApplication = form.save(commit=False)
    application.user = request.user
    application.save()
    return application


def _safe_delete_document(doc_storage: Any, doc_name: str) -> None:
    if doc_storage and doc_name:
        try:
            doc_storage.delete(doc_name)
        except OSError:
            return


class AccountApiView(BaseJsonApiView):
    """Ανάκτηση και πλήρης ενημέρωση προφίλ αυθεντικοποιημένου χρήστη."""

    http_method_names: list[str] = ['get', 'put', 'head', 'options']

    def get(self, request: HttpRequest) -> JsonResponse:
        payload = {
            'user': serialize_account(request.user),
            'counts': _account_counts(request.user),
            'assigned_quizzes': _assigned_quiz_summaries(request),
        }
        return api_json_response(payload)

    def put(self, request: HttpRequest) -> JsonResponse:
        data = parse_json_object(request)
        user = User.objects.get(pk=request.user.pk)
        email, first_name, last_name = _validate_profile_update(data, user.pk)
        user.email = email
        user.first_name = first_name
        user.last_name = last_name
        user.save(update_fields=['email', 'first_name', 'last_name'])
        return api_json_response({'message': 'Το προφίλ ενημερώθηκε.', 'user': serialize_account(user)})


class RoleApplicationListApiView(BaseJsonApiView):
    """Λίστα και υποβολή αιτήσεων ρόλου (multipart/form-data για βεβαίωση)."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']

    def get(self, request: HttpRequest) -> JsonResponse:
        sort_by = parse_sort_param(request, ROLE_APP_SORT_FIELDS, '-created_at')
        fields = parse_fields_param(request, ROLE_APP_FIELDS)
        limit, offset = parse_pagination(request)
        qs = _filtered_role_apps(request).order_by(sort_by, 'id')
        total = qs.count()
        items = [project_fields(serialize_role_application(a), fields) for a in qs[offset:offset + limit]]
        return api_json_response(build_list_payload(items, total, limit, offset))

    def post(self, request: HttpRequest) -> JsonResponse:
        app = _create_role_application(request)
        location = reverse('api_role_application_detail', args=[app.pk])
        return api_json_response(serialize_role_application(app), status=201, headers={'Location': location})


class RoleApplicationDetailApiView(BaseJsonApiView):
    """Ανάκτηση και ανάκληση (DELETE) εκκρεμούς αίτησης ρόλου."""

    http_method_names: list[str] = ['get', 'delete', 'head', 'options']

    def _get_authorized(self, request: HttpRequest, pk: int) -> RoleApplication:
        app = RoleApplication.objects.filter(pk=pk).first()
        if app is None:
            raise ApiError('Η αίτηση ρόλου δεν βρέθηκε.', 404)
        require_owner_or_admin(request.user, app.user_id)
        return app

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        return api_json_response(serialize_role_application(self._get_authorized(request, pk)))

    def delete(self, request: HttpRequest, pk: int) -> HttpResponse:
        app = self._get_authorized(request, pk)
        if app.status != 'pending':
            raise ApiError('Μόνο εκκρεμείς αιτήσεις μπορούν να ανακληθούν.', 409)
        doc_storage, doc_name = (app.document.storage, app.document.name) if app.document else (None, '')
        app.delete()
        _safe_delete_document(doc_storage, doc_name)
        return HttpResponse(status=204)
