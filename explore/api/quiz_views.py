from __future__ import annotations

import uuid
from typing import Any
from uuid import UUID

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse

from explore.models import Quiz, QuizAssignment, QuizAttempt, QuizQuestion
from explore.services import (
    fetch_europeana_record_metadata,
    generate_quiz_questions_with_status,
)

from .base import BaseJsonApiView
from .serializers import (
    serialize_assignment,
    serialize_attempt,
    serialize_question,
    serialize_quiz_detail,
    serialize_quiz_summary,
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
from .validators import (
    is_owner_or_admin,
    optional_bool,
    optional_str,
    parse_bool_param,
    require_bool,
    require_choice,
    require_int_range,
    require_owner_or_admin,
    require_str,
    validate_record_id,
)

QUIZ_SORT_FIELDS: set[str] = {'created_at', 'title', 'questions_count'}
QUIZ_FIELDS: set[str] = {
    'id', 'title', 'description', 'is_public', 'owner',
    'questions_count', 'created_at', 'url', 'share_id',
}
QUESTION_SORT_FIELDS: set[str] = {'id', 'prompt'}
QUESTION_FIELDS: set[str] = {'id', 'prompt', 'options', 'record_id', 'image', 'correct_answer'}
ASSIGNMENT_SORT_FIELDS: set[str] = {'assigned_at', 'id'}
ASSIGNMENT_FIELDS: set[str] = {'id', 'user_id', 'username', 'assigned_at'}
ATTEMPT_SORT_FIELDS: set[str] = {'submitted_at', 'score', 'id'}
ATTEMPT_FIELDS: set[str] = {'id', 'username', 'score', 'total_questions', 'submitted_at'}
ANSWER_CHOICES: set[str] = {'a', 'b', 'c'}


def _get_quiz(pk: int) -> Quiz:
    qs = Quiz.objects.filter(pk=pk).select_related('owner').prefetch_related('questions')
    quiz = qs.first()
    if quiz is None:
        raise ApiError('Το κουίζ δεν βρέθηκε.', 404)
    return quiz


def _quiz_access(request: HttpRequest, quiz: Quiz) -> tuple[bool, bool]:
    if not request.user.is_authenticated:
        return False, False
    is_owner = is_owner_or_admin(request.user, quiz.owner_id)
    is_assigned = QuizAssignment.objects.filter(quiz=quiz, user=request.user).exists()
    return is_owner, is_assigned


def _assert_quiz_readable(request: HttpRequest, quiz: Quiz) -> tuple[bool, bool]:
    is_owner, is_assigned = _quiz_access(request, quiz)
    if quiz.is_public or is_owner or is_assigned:
        return is_owner, is_assigned
    if not request.user.is_authenticated:
        raise ApiError('Απαιτείται έγκυρο Bearer token για ιδιωτικό κουίζ.', 401)
    raise ApiError('Δεν έχετε δικαίωμα προβολής αυτού του κουίζ.', 403)


def _base_quiz_qs() -> QuerySet[Quiz]:
    return Quiz.objects.select_related('owner').annotate(
        questions_count=Count('questions', distinct=True)
    )


def _auth_scoped_quizzes(request: HttpRequest, scope: str, base: QuerySet[Quiz]) -> QuerySet[Quiz]:
    if not request.user.is_authenticated:
        raise ApiError('Απαιτείται έγκυρο Bearer token για αυτό το scope.', 401)
    if scope == 'mine':
        return base.filter(owner=request.user)
    if scope == 'assigned':
        return base.filter(assignments__user=request.user).distinct()
    if scope == 'all':
        if not request.user.is_superuser:
            raise ApiError('Απαιτούνται δικαιώματα διαχειριστή.', 403)
        return base
    raise ApiError('Μη έγκυρη τιμή για scope (public|mine|assigned|all).', 400)


def _scoped_quizzes(request: HttpRequest) -> tuple[QuerySet[Quiz], str]:
    scope = request.GET.get('scope', 'public').strip().lower()
    base = _base_quiz_qs()
    if scope == 'public':
        return base.filter(is_public=True), scope
    return _auth_scoped_quizzes(request, scope, base), scope


def _filter_quizzes(request: HttpRequest, qs: QuerySet[Quiz], scope: str) -> QuerySet[Quiz]:
    if (is_pub := parse_bool_param(request, 'is_public')) is not None:
        if scope == 'public' and not is_pub:
            raise ApiError('Δεν επιτρέπεται προβολή ξένων ιδιωτικών κουίζ.', 403)
        qs = qs.filter(is_public=is_pub)
    if query := request.GET.get('q', '').strip()[:180]:
        qs = qs.filter(title__icontains=query)
    return qs


def _serialize_quiz_row(
    request: HttpRequest, quiz: Quiz, fields: set[str] | None, include_priv: bool
) -> dict[str, Any]:
    detail_url = request.build_absolute_uri(reverse('api_quiz_detail', args=[quiz.pk]))
    data = serialize_quiz_summary(quiz, detail_url, include_private=include_priv)
    return project_fields(data, fields) if fields is not None else data


def _apply_download_headers(request: HttpRequest, response: JsonResponse, quiz_pk: int) -> None:
    if request.GET.get('download') == '1':
        response['Content-Disposition'] = f'attachment; filename="mnemia-quiz-{quiz_pk}.json"'
        response['X-Content-Type-Options'] = 'nosniff'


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


def _attach_quiz_meta(
    request: HttpRequest, quiz: Quiz, payload: dict[str, Any], is_owner: bool, is_assigned: bool
) -> None:
    if request.user.is_authenticated:
        attempts_qs = quiz.attempts.select_related('user')
        if not is_owner:
            attempts_qs = attempts_qs.filter(user=request.user)
        payload['attempts'] = [serialize_attempt(a) for a in attempts_qs]
    payload['is_owner'] = is_owner
    payload['is_assigned'] = is_assigned
    if is_owner:
        payload['assignments'] = [
            serialize_assignment(a) for a in quiz.assignments.select_related('user')
        ]


def _bulk_create_generated(quiz: Quiz, generated: list[dict[str, str]]) -> list[QuizQuestion]:
    rows = [
        QuizQuestion(
            quiz=quiz, prompt=q['prompt'], option_a=q['option_a'],
            option_b=q['option_b'], option_c=q['option_c'],
            correct_answer=q['correct_answer'],
            record_id=q.get('record_id', ''), image=q.get('image', ''),
        )
        for q in generated
    ]
    with transaction.atomic():
        return QuizQuestion.objects.bulk_create(rows)


def _validate_submitted_answers(questions: list[QuizQuestion], raw_answers: Any) -> dict[str, Any]:
    if not isinstance(raw_answers, dict):
        raise ApiError('Το πεδίο answers πρέπει να είναι αντικείμενο JSON.', 400)
    valid_ids = {str(q.pk) for q in questions}
    unknown = set(map(str, raw_answers.keys())) - valid_ids
    if unknown:
        raise ApiError(f'Άγνωστα αναγνωριστικά ερωτήσεων: {", ".join(sorted(unknown))}.', 400)
    return {str(k): v for k, v in raw_answers.items()}


def _score_submission(quiz: Quiz, raw_answers: Any) -> tuple[int, int]:
    questions = list(quiz.questions.all())
    if not questions:
        raise ApiError('Το κουίζ δεν περιέχει ερωτήσεις για υποβολή.', 400)
    answers = _validate_submitted_answers(questions, raw_answers)
    score = 0
    for q in questions:
        choice = answers.get(str(q.pk), '')
        if not isinstance(choice, str) or (norm := choice.strip().lower()) not in ANSWER_CHOICES | {''}:
            raise ApiError('Κάθε απάντηση πρέπει να είναι a, b ή c.', 400)
        if norm == q.correct_answer:
            score += 1
    return score, len(questions)


class QuizListApiView(BaseJsonApiView):
    """Λίστα κουίζ (public/mine/assigned/all) και δημιουργία νέου κουίζ."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {'post': ('explore.create_educational_quiz',)}

    def get(self, request: HttpRequest) -> JsonResponse:
        qs, scope = _scoped_quizzes(request)
        qs = _filter_quizzes(request, qs, scope)
        sort_by = parse_sort_param(request, QUIZ_SORT_FIELDS, '-created_at')
        fields = parse_fields_param(request, QUIZ_FIELDS)
        limit, offset = parse_pagination(request)
        ordered, priv = qs.order_by(sort_by, 'id'), scope in ('mine', 'all')
        items = [_serialize_quiz_row(request, q, fields, priv) for q in ordered[offset:offset + limit]]
        response = api_json_response(build_list_payload(items, ordered.count(), limit, offset))
        is_anon_pub = scope == 'public' and not request.user.is_authenticated
        response['Cache-Control'] = 'public, max-age=60' if is_anon_pub else 'no-store'
        return response

    def post(self, request: HttpRequest) -> JsonResponse:
        quiz = Quiz.objects.create(owner=request.user, **_parse_quiz_payload(request, False))
        location = reverse('api_quiz_detail', args=[quiz.pk])
        payload = serialize_quiz_detail(quiz, include_answer=True, include_private=True)
        return api_json_response(payload, status=201, headers={'Location': location})


class QuizDetailApiView(BaseJsonApiView):
    """Ανάκτηση, πλήρης ενημέρωση (PUT) και διαγραφή (DELETE) κουίζ."""

    http_method_names: list[str] = ['get', 'put', 'delete', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {
        'put': ('explore.change_quiz',),
        'delete': ('explore.delete_quiz',),
    }

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        is_owner, is_assigned = _assert_quiz_readable(request, quiz)
        payload = serialize_quiz_detail(quiz, include_answer=is_owner, include_private=is_owner)
        _attach_quiz_meta(request, quiz, payload, is_owner, is_assigned)
        response = api_json_response(payload)
        _apply_download_headers(request, response, quiz.pk)
        is_anon_pub = quiz.is_public and not request.user.is_authenticated
        response['Cache-Control'] = 'public, max-age=60' if is_anon_pub else 'no-store'
        return response

    def put(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        for key, value in _parse_quiz_payload(request, require_public=True).items():
            setattr(quiz, key, value)
        quiz.save(update_fields=['title', 'description', 'is_public'])
        payload = serialize_quiz_detail(quiz, include_answer=True, include_private=True)
        return api_json_response({'message': 'Το κουίζ ενημερώθηκε.', 'quiz': payload})

    def delete(self, request: HttpRequest, pk: int) -> HttpResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        quiz.delete()
        return HttpResponse(status=204)


class QuizShareApiView(BaseJsonApiView):
    """Δημόσια ανάκτηση κουίζ μέσω μοναδικού UUID share_id (χωρίς απαντήσεις)."""

    http_method_names: list[str] = ['get', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')

    def get(self, request: HttpRequest, share_id: UUID) -> JsonResponse:
        qs = Quiz.objects.filter(share_id=share_id).select_related('owner').prefetch_related('questions')
        quiz = qs.first()
        if quiz is None:
            raise ApiError('Το κουίζ δεν βρέθηκε.', 404)
        response = api_json_response(serialize_quiz_detail(quiz, include_answer=False))
        _apply_download_headers(request, response, quiz.pk)
        response['Cache-Control'] = 'no-store'
        return response


class QuizShareRegenerateApiView(BaseJsonApiView):
    """Ανανέωση του μοναδικού UUID share_id ενός κουίζ."""

    http_method_names: list[str] = ['put', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {'put': ('explore.change_quiz',)}

    def put(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        quiz.share_id = uuid.uuid4()
        quiz.save(update_fields=['share_id'])
        share_url = request.build_absolute_uri(reverse('api_quiz_share', args=[quiz.share_id]))
        payload = {'message': 'Δημιουργήθηκε νέο share_id.', 'share_id': str(quiz.share_id), 'share_url': share_url}
        return api_json_response(payload)


class QuizQuestionListApiView(BaseJsonApiView):
    """Υποπόρος ερωτήσεων κουίζ (GET, POST)."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {'post': ('explore.add_quizquestion',)}

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        is_owner, _ = _assert_quiz_readable(request, quiz)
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
    """Ανάκτηση, πλήρης ενημέρωση (PUT) και διαγραφή (DELETE) ερώτησης."""

    http_method_names: list[str] = ['get', 'put', 'delete', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {
        'put': ('explore.change_quizquestion',),
        'delete': ('explore.delete_quizquestion',),
    }

    def get(self, request: HttpRequest, pk: int, question_pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        is_owner, _ = _assert_quiz_readable(request, quiz)
        return api_json_response(serialize_question(_get_question(quiz, question_pk), is_owner))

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


class QuizQuestionGenerateApiView(BaseJsonApiView):
    """Αυτόματη δημιουργία ερωτήσεων από το Europeana API (backend)."""

    http_method_names: list[str] = ['post', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {'post': ('explore.add_quizquestion',)}

    def post(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        data = parse_json_object(request)
        query = require_str(data, 'q', 200)
        count = require_int_range(data, 'count', 1, 5, default=3)
        generated, error, status_code = generate_quiz_questions_with_status(query, count=count)
        if error:
            raise ApiError(error, status_code)
        created = _bulk_create_generated(quiz, generated)
        results = [serialize_question(q, include_answer=True) for q in created]
        location = reverse('api_quiz_question_list', args=[quiz.pk])
        payload = {'message': f'Δημιουργήθηκαν {len(created)} ερωτήσεις.', 'count': len(created), 'results': results}
        return api_json_response(payload, status=201, headers={'Location': location})


class QuizAssignmentListApiView(BaseJsonApiView):
    """Διαχείριση αναθέσεων κουίζ σε χρήστες."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {'post': ('explore.change_quiz',)}

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        sort_by = parse_sort_param(request, ASSIGNMENT_SORT_FIELDS, '-assigned_at')
        fields = parse_fields_param(request, ASSIGNMENT_FIELDS)
        limit, offset = parse_pagination(request)
        qs = quiz.assignments.select_related('user').order_by(sort_by, 'id')
        items = [project_fields(serialize_assignment(a), fields) for a in qs[offset:offset + limit]]
        return api_json_response(build_list_payload(items, qs.count(), limit, offset))

    def post(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        username = require_str(parse_json_object(request), 'username', 150)
        target = User.objects.filter(username__iexact=username).first()
        if target is None:
            raise ApiError('Δεν βρέθηκε χρήστης με αυτό το username.', 404)
        if target.pk == quiz.owner_id:
            raise ApiError('Δεν μπορείτε να αναθέσετε το κουίζ στον ιδιοκτήτη του.', 400)
        if QuizAssignment.objects.filter(quiz=quiz, user=target).exists():
            raise ApiError('Ο χρήστης έχει ήδη προστεθεί σε αυτό το κουίζ.', 409)
        assignment = QuizAssignment.objects.create(quiz=quiz, user=target)
        location = reverse('api_quiz_assignment_detail', args=[quiz.pk, assignment.pk])
        return api_json_response(serialize_assignment(assignment), status=201, headers={'Location': location})


class QuizAssignmentDetailApiView(BaseJsonApiView):
    """Ανάκληση ανάθεσης κουίζ από χρήστη (DELETE)."""

    http_method_names: list[str] = ['delete', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {'delete': ('explore.change_quiz',)}

    def delete(self, request: HttpRequest, pk: int, assignment_pk: int) -> HttpResponse:
        quiz = _get_quiz(pk)
        require_owner_or_admin(request.user, quiz.owner_id)
        assignment = QuizAssignment.objects.filter(pk=assignment_pk, quiz=quiz).first()
        if assignment is None:
            raise ApiError('Η ανάθεση δεν βρέθηκε.', 404)
        assignment.delete()
        return HttpResponse(status=204)


class QuizAttemptListApiView(BaseJsonApiView):
    """Προβολή και υποβολή προσπαθειών κουίζ με αυτόματη βαθμολόγηση."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        is_owner, _ = _assert_quiz_readable(request, quiz)
        sort_by = parse_sort_param(request, ATTEMPT_SORT_FIELDS, '-submitted_at')
        fields = parse_fields_param(request, ATTEMPT_FIELDS)
        limit, offset = parse_pagination(request)
        qs = quiz.attempts.select_related('user')
        if not is_owner:
            qs = qs.filter(user=request.user)
        ordered = qs.order_by(sort_by, 'id')
        items = [project_fields(serialize_attempt(a), fields) for a in ordered[offset:offset + limit]]
        return api_json_response(build_list_payload(items, ordered.count(), limit, offset))

    def post(self, request: HttpRequest, pk: int) -> JsonResponse:
        quiz = _get_quiz(pk)
        _assert_quiz_readable(request, quiz)
        data = parse_json_object(request)
        score, total = _score_submission(quiz, data.get('answers'))
        attempt = QuizAttempt.objects.create(
            quiz=quiz, user=request.user, score=score, total_questions=total
        )
        payload = serialize_attempt(attempt)
        payload['message'] = f'Η προσπάθεια υποβλήθηκε ({score}/{total}).'
        location = reverse('api_quiz_attempt_list', args=[quiz.pk])
        return api_json_response(payload, status=201, headers={'Location': location})
