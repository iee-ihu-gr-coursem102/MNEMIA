from __future__ import annotations

from typing import Any

from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse

from explore.models import Quiz, QuizQuestion
from explore.services import fetch_europeana_record_metadata

from .base import BaseJsonApiView
from .serializers import serialize_question, serialize_quiz_detail, serialize_quiz_summary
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
from .validators import (
    is_owner_or_admin,
    optional_bool,
    optional_str,
    parse_bool_param,
    require_bool,
    require_choice,
    require_owner_or_admin,
    require_str,
    validate_record_id,
)

QUIZ_SORT_FIELDS: set[str] = {'created_at', 'title', 'questions_count'}
QUIZ_FIELDS: set[str] = {
    'id', 'title', 'description', 'is_public', 'owner', 'questions_count', 'created_at', 'url',
}
QUESTION_SORT_FIELDS: set[str] = {'id', 'prompt'}
QUESTION_FIELDS: set[str] = {'id', 'prompt', 'options', 'record_id', 'image', 'correct_answer'}
ANSWER_CHOICES: set[str] = {'a', 'b', 'c'}


def _get_quiz(pk: int) -> Quiz:
    quiz = Quiz.objects.filter(pk=pk).select_related('owner').prefetch_related('questions').first()
    if quiz is None:
        raise ApiError('Το κουίζ δεν βρέθηκε.', 404)
    return quiz


def _assert_quiz_readable(request: HttpRequest, quiz: Quiz) -> bool:
    is_owner = is_owner_or_admin(request.user, quiz.owner_id)
    if quiz.is_public or is_owner:
        return is_owner
    if not request.user.is_authenticated:
        raise ApiError('Απαιτείται έγκυρο Bearer token για ιδιωτικό κουίζ.', 401)
    raise ApiError('Δεν έχετε δικαίωμα προβολής αυτού του κουίζ.', 403)


def _base_quiz_qs() -> QuerySet[Quiz]:
    return Quiz.objects.select_related('owner').annotate(
        questions_count=Count('questions', distinct=True)
    )


def _scoped_quizzes(request: HttpRequest) -> tuple[QuerySet[Quiz], str]:
    scope = request.GET.get('scope', 'public').strip().lower()
    base = _base_quiz_qs()
    if scope == 'public':
        return base.filter(is_public=True), scope
    if not request.user.is_authenticated:
        raise ApiError('Απαιτείται έγκυρο Bearer token για αυτό το scope.', 401)
    if scope == 'mine':
        return base.filter(owner=request.user), scope
    if scope == 'all':
        if not request.user.is_superuser:
            raise ApiError('Απαιτούνται δικαιώματα διαχειριστή.', 403)
        return base, scope
    raise ApiError('Μη έγκυρη τιμή για scope (public|mine|all).', 400)


def _filter_quizzes(request: HttpRequest, qs: QuerySet[Quiz], scope: str) -> QuerySet[Quiz]:
    if (is_pub := parse_bool_param(request, 'is_public')) is not None:
        if scope == 'public' and not is_pub:
            raise ApiError('Δεν επιτρέπεται προβολή ξένων ιδιωτικών κουίζ.', 403)
        qs = qs.filter(is_public=is_pub)
    if query := request.GET.get('q', '').strip()[:180]:
        qs = qs.filter(title__icontains=query)
    return qs


def _serialize_quiz_row(
    request: HttpRequest, quiz: Quiz, fields: set[str] | None
) -> dict[str, Any]:
    detail_url = request.build_absolute_uri(reverse('api_quiz_detail', args=[quiz.pk]))
    data = serialize_quiz_summary(quiz, detail_url)
    return project_fields(data, fields) if fields is not None else data


def _resolve_question_image(record_id: str) -> tuple[str, str | None]:
    if not record_id:
        return '', None
    image = fetch_europeana_record_metadata(record_id).get('image', '')
    warning = None if image else 'Δεν βρέθηκε εικόνα HTTPS για το συγκεκριμένο record_id.'
    return image, warning


def _parse_quiz_payload(request: HttpRequest, require_public: bool) -> dict[str, Any]:
    data = parse_json_object(request)
    is_pub = require_bool(data, 'is_public') if require_public else optional_bool(data, 'is_public', False)
    return {
        'title': require_str(data, 'title', 180),
        'description': optional_str(data, 'description', 5000),
        'is_public': is_pub,
    }


def _parse_question_fields(data: dict[str, Any]) -> dict[str, str]:
    return {
        'prompt': require_str(data, 'prompt', 500),
        'option_a': require_str(data, 'option_a', 300),
        'option_b': require_str(data, 'option_b', 300),
        'option_c': require_str(data, 'option_c', 300),
        'correct_answer': require_choice(data, 'correct_answer', ANSWER_CHOICES),
        'record_id': validate_record_id(data, required=False),
    }


def _get_question(quiz: Quiz, question_pk: int) -> QuizQuestion:
    question = QuizQuestion.objects.filter(pk=question_pk, quiz=quiz).first()
    if question is None:
        raise ApiError('Η ερώτηση δεν βρέθηκε.', 404)
    return question


class QuizListApiView(BaseJsonApiView):
    """Λίστα κουίζ (public/mine/all) και δημιουργία νέου κουίζ (#25)."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {
        'post': ('explore.create_educational_quiz',),
    }

    def get(self, request: HttpRequest) -> JsonResponse:
        qs, scope = _scoped_quizzes(request)
        qs = _filter_quizzes(request, qs, scope)
        sort_by = parse_sort_param(request, QUIZ_SORT_FIELDS, '-created_at')
        fields = parse_fields_param(request, QUIZ_FIELDS)
        limit, offset = parse_pagination(request)
        ordered = qs.order_by(sort_by, 'id')
        items = [_serialize_quiz_row(request, q, fields) for q in ordered[offset:offset + limit]]
        response = api_json_response(build_list_payload(items, ordered.count(), limit, offset))
        is_anon_pub = scope == 'public' and not request.user.is_authenticated
        response['Cache-Control'] = 'public, max-age=60' if is_anon_pub else 'no-store'
        return response

    def post(self, request: HttpRequest) -> JsonResponse:
        payload_data = _parse_quiz_payload(request, require_public=False)
        quiz = Quiz.objects.create(owner=request.user, **payload_data)
        location = reverse('api_quiz_detail', args=[quiz.pk])
        payload = serialize_quiz_detail(quiz, include_answer=True)
        return api_json_response(payload, status=201, headers={'Location': location})


class QuizDetailApiView(BaseJsonApiView):
    """Ανάκτηση, ενημέρωση (PUT) και διαγραφή (DELETE) κουίζ (#25)."""

    http_method_names: list[str] = ['get', 'put', 'delete', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {
        'put': ('explore.change_quiz',),
        'delete': ('explore.delete_quiz',),
    }

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        is_owner = _assert_quiz_readable(request, quiz)
        payload = serialize_quiz_detail(quiz, include_answer=is_owner)
        if request.user.is_authenticated:
            payload['is_owner'] = is_owner
        response = api_json_response(payload)
        is_anon_pub = quiz.is_public and not request.user.is_authenticated
        response['Cache-Control'] = 'public, max-age=60' if is_anon_pub else 'no-store'
        return response

    def put(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        for key, value in _parse_quiz_payload(request, require_public=True).items():
            setattr(quiz, key, value)
        quiz.save(update_fields=['title', 'description', 'is_public'])
        payload = serialize_quiz_detail(quiz, include_answer=True)
        return api_json_response({'message': 'Το κουίζ ενημερώθηκε.', 'quiz': payload})

    def delete(self, request: HttpRequest, pk: int) -> HttpResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        quiz.delete()
        return HttpResponse(status=204)


class QuizQuestionListApiView(BaseJsonApiView):
    """Υποπόρος ερωτήσεων κουίζ (GET, POST) (#25)."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {'post': ('explore.add_quizquestion',)}

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        is_owner = _assert_quiz_readable(request, quiz)
        sort_by = parse_sort_param(request, QUESTION_SORT_FIELDS, 'id')
        fields = parse_fields_param(request, QUESTION_FIELDS)
        limit, offset = parse_pagination(request)
        qs = quiz.questions.all().order_by(sort_by, 'id')
        items = [project_fields(serialize_question(q, is_owner), fields) for q in qs[offset:offset + limit]]
        return api_json_response(build_list_payload(items, qs.count(), limit, offset))

    def post(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        fields_data = _parse_question_fields(parse_json_object(request))
        image, warning = _resolve_question_image(fields_data['record_id'])
        question = QuizQuestion.objects.create(quiz=quiz, image=image, **fields_data)
        payload = serialize_question(question, include_answer=True)
        if warning:
            payload['warning'] = warning
        location = reverse('api_quiz_question_detail', args=[quiz.pk, question.pk])
        return api_json_response(payload, status=201, headers={'Location': location})


class QuizQuestionDetailApiView(BaseJsonApiView):
    """Ανάκτηση, ενημέρωση (PUT) και διαγραφή (DELETE) ερώτησης κουίζ (#25)."""

    http_method_names: list[str] = ['get', 'put', 'delete', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {
        'put': ('explore.change_quizquestion',),
        'delete': ('explore.delete_quizquestion',),
    }

    def get(self, request: HttpRequest, pk: int, question_pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        is_owner = _assert_quiz_readable(request, quiz)
        question = _get_question(quiz, question_pk)
        return api_json_response(serialize_question(question, include_answer=is_owner))

    def put(self, request: HttpRequest, pk: int, question_pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        question = _get_question(quiz, question_pk)
        old_record_id = question.record_id
        for key, value in _parse_question_fields(parse_json_object(request)).items():
            setattr(question, key, value)
        warning: str | None = None
        if question.record_id != old_record_id:
            question.image, warning = _resolve_question_image(question.record_id)
        question.save()
        payload = serialize_question(question, include_answer=True)
        if warning:
            payload['warning'] = warning
        return api_json_response({'message': 'Η ερώτηση ενημερώθηκε.', 'question': payload})

    def delete(self, request: HttpRequest, pk: int, question_pk: int) -> HttpResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        _get_question(quiz, question_pk).delete()
        return HttpResponse(status=204)