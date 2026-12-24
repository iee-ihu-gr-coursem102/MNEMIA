from __future__ import annotations

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render


def _deprecated_api_response(target: str) -> JsonResponse:
    return JsonResponse(
        {'error': f'Το παλαιό endpoint καταργήθηκε. Χρησιμοποιήστε το {target}.'},
        status=410,
        json_dumps_params={'ensure_ascii': False},
    )


def quiz_create(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        return _deprecated_api_response('/api/v1/quizzes/')
    context = {'heading': 'Νέο εκπαιδευτικό κουίζ', 'editor_mode': 'quiz_create'}
    return render(request, 'explore/editor.html', context)


def quiz_detail(request: HttpRequest, pk: int) -> HttpResponse:
    return render(request, 'explore/quiz_detail.html', {'quiz_pk': pk})


def quiz_delete(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response(f'/api/v1/quizzes/{pk}/')


def quiz_add_question(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response(f'/api/v1/quizzes/{pk}/questions/')


def quiz_edit_question(request: HttpRequest, pk: int, question_pk: int) -> HttpResponse:
    if request.method == 'POST':
        return _deprecated_api_response(f'/api/v1/quizzes/{pk}/questions/{question_pk}/')
    context = {
        'heading': 'Επεξεργασία ερώτησης',
        'editor_mode': 'question_edit',
        'quiz_pk': pk,
        'question_pk': question_pk,
    }
    return render(request, 'explore/editor.html', context)


def quiz_delete_question(request: HttpRequest, pk: int, question_pk: int) -> HttpResponse:
    return _deprecated_api_response(f'/api/v1/quizzes/{pk}/questions/{question_pk}/')


def quiz_generate_questions(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response(f'/api/v1/quizzes/{pk}/questions/generate/')


def quiz_assign_user(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response(f'/api/v1/quizzes/{pk}/assignments/')


def quiz_submit(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response(f'/api/v1/quizzes/{pk}/attempts/')


def quiz_regenerate_share_id(request: HttpRequest, pk: int) -> HttpResponse:
    return _deprecated_api_response(f'/api/v1/quizzes/{pk}/share/')