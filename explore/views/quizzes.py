from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from explore.forms import QuizAssignUserForm, QuizForm, QuizQuestionForm
from explore.models import Quiz, QuizAssignment, QuizQuestion
from explore.services import fetch_europeana_record_metadata


def _is_quiz_owner(user: AbstractBaseUser | AnonymousUser, quiz: Quiz) -> bool:
    return user.is_authenticated and (user.pk == quiz.owner_id or user.is_superuser)


def _can_view_quiz(request: HttpRequest, quiz: Quiz, is_owner: bool) -> bool:
    if is_owner or quiz.is_public:
        return True
    if request.GET.get('share', '').strip() == str(quiz.share_id):
        return True
    if request.user.is_authenticated:
        return QuizAssignment.objects.filter(quiz=quiz, user=request.user).exists()
    return False


def _resolve_question_image(record_id: str) -> str:
    if not record_id:
        return ''
    return fetch_europeana_record_metadata(record_id).get('image', '')


def _get_owned_quiz(request: HttpRequest, pk: int, perm: str) -> Quiz:
    quiz = get_object_or_404(Quiz, pk=pk)
    if not _is_quiz_owner(request.user, quiz) or not request.user.has_perm(perm):
        raise PermissionDenied
    return quiz


@login_required
def quiz_create(request: HttpRequest) -> HttpResponse:
    if not request.user.has_perm('explore.create_educational_quiz'):
        raise PermissionDenied
    form = QuizForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        quiz = form.save(commit=False)
        quiz.owner = request.user
        quiz.save()
        messages.success(request, 'Το εκπαιδευτικό κουίζ δημιουργήθηκε.')
        return redirect('quiz_detail', pk=quiz.pk)
    return render(request, 'explore/editor.html', {'form': form, 'heading': 'Νέο κουίζ'})


def quiz_detail(request: HttpRequest, pk: int) -> HttpResponse:
    quiz = get_object_or_404(Quiz, pk=pk)
    is_owner = _is_quiz_owner(request.user, quiz)
    if not _can_view_quiz(request, quiz, is_owner):
        raise PermissionDenied
    context = {
        'quiz': quiz,
        'is_owner': is_owner,
        'questions': quiz.questions.all(),
        'question_form': QuizQuestionForm() if is_owner else None,
        'assign_form': QuizAssignUserForm() if is_owner else None,
        'assignments': quiz.assignments.select_related('user') if is_owner else [],
    }
    return render(request, 'explore/quiz_detail.html', context)


@login_required
@require_POST
def quiz_delete(request: HttpRequest, pk: int) -> HttpResponse:
    quiz = _get_owned_quiz(request, pk, 'explore.delete_quiz')
    quiz.delete()
    messages.success(request, 'Το κουίζ διαγράφηκε.')
    return redirect('profile')


@login_required
@require_POST
def quiz_add_question(request: HttpRequest, pk: int) -> HttpResponse:
    quiz = _get_owned_quiz(request, pk, 'explore.add_quizquestion')
    form = QuizQuestionForm(request.POST)
    if form.is_valid():
        question = form.save(commit=False)
        question.quiz = quiz
        question.image = _resolve_question_image(question.record_id)
        question.save()
        messages.success(request, 'Η ερώτηση προστέθηκε στο κουίζ.')
    else:
        messages.error(request, 'Έλεγξε τα πεδία της ερώτησης.')
    return redirect('quiz_detail', pk=pk)


@login_required
def quiz_edit_question(request: HttpRequest, pk: int, question_pk: int) -> HttpResponse:
    quiz = _get_owned_quiz(request, pk, 'explore.change_quizquestion')
    question = get_object_or_404(QuizQuestion, pk=question_pk, quiz=quiz)
    form = QuizQuestionForm(request.POST or None, instance=question)
    if request.method == 'POST' and form.is_valid():
        updated = form.save(commit=False)
        updated.image = _resolve_question_image(updated.record_id)
        updated.save()
        messages.success(request, 'Η ερώτηση ενημερώθηκε.')
        return redirect('quiz_detail', pk=pk)
    return render(request, 'explore/editor.html', {'form': form, 'heading': 'Επεξεργασία ερώτησης'})


@login_required
@require_POST
def quiz_delete_question(request: HttpRequest, pk: int, question_pk: int) -> HttpResponse:
    quiz = _get_owned_quiz(request, pk, 'explore.delete_quizquestion')
    question = get_object_or_404(QuizQuestion, pk=question_pk, quiz=quiz)
    question.delete()
    messages.success(request, 'Η ερώτηση διαγράφηκε.')
    return redirect('quiz_detail', pk=pk)