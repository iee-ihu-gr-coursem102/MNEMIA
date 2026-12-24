from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser

from explore.models import (
    Collection,
    CollectionItem,
    Favorite,
    Quiz,
    QuizAssignment,
    QuizAttempt,
    QuizQuestion,
    RoleApplication,
)
from explore.roles import role_for


def _iso_or_none(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def _account_permissions(user: AbstractBaseUser) -> dict[str, bool]:
    is_admin = bool(user.is_superuser)
    return {
        'can_add_favorite': is_admin or user.has_perm('explore.add_favorite'),
        'can_add_collection': is_admin or user.has_perm('explore.add_collection'),
        'can_create_educational': is_admin or user.has_perm('explore.create_educational'),
        'can_publish_exhibition': is_admin or user.has_perm('explore.publish_exhibition'),
        'can_create_quiz': is_admin or user.has_perm('explore.create_educational_quiz'),
    }


def serialize_account(user: AbstractBaseUser) -> dict[str, Any]:
    return {
        'id': user.pk,
        'username': getattr(user, 'username', ''),
        'email': getattr(user, 'email', ''),
        'first_name': getattr(user, 'first_name', ''),
        'last_name': getattr(user, 'last_name', ''),
        'role': role_for(user),
        'is_staff': bool(getattr(user, 'is_staff', False)),
        'date_joined': _iso_or_none(getattr(user, 'date_joined', None)),
        'last_login': _iso_or_none(getattr(user, 'last_login', None)),
        'permissions': _account_permissions(user),
    }


def serialize_role_application(app: RoleApplication) -> dict[str, Any]:
    return {
        'id': app.pk,
        'requested_role': app.requested_role,
        'full_name': app.full_name,
        'organization': app.organization,
        'explanation': app.explanation,
        'status': app.status,
        'status_label': app.get_status_display(),
        'review_note': app.review_note,
        'has_document': bool(app.document),
        'created_at': app.created_at.isoformat(),
        'reviewed_at': _iso_or_none(app.reviewed_at),
    }


def serialize_favorite(fav: Favorite) -> dict[str, Any]:
    return {
        'id': fav.pk,
        'record_id': fav.record_id,
        'title': fav.title,
        'image': fav.image,
        'url': fav.url,
        'provider': fav.provider,
        'created_at': fav.created_at.isoformat(),
    }


def serialize_collection_item(
    item: CollectionItem, metadata: dict[str, str] | None = None
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        'id': item.pk,
        'record_id': item.record_id,
        'title': item.title,
        'url': item.url,
    }
    if metadata is not None:
        payload['metadata'] = metadata
    return payload


def serialize_collection_summary(collection: Collection, detail_url: str) -> dict[str, Any]:
    return {
        'id': collection.pk,
        'title': collection.title,
        'description': collection.description,
        'kind': collection.kind,
        'kind_label': collection.get_kind_display(),
        'is_public': collection.is_public,
        'owner': collection.owner.username,
        'items_count': getattr(collection, 'items_count', collection.items.count()),
        'created_at': collection.created_at.isoformat(),
        'url': detail_url,
    }


def _collection_base_payload(collection: Collection, items_count: int) -> dict[str, Any]:
    return {
        'id': collection.pk,
        'title': collection.title,
        'description': collection.description,
        'kind': collection.kind,
        'kind_label': collection.get_kind_display(),
        'is_public': collection.is_public,
        'owner': collection.owner.username,
        'items_count': items_count,
        'created_at': collection.created_at.isoformat(),
    }


def serialize_collection_detail(
    collection: Collection,
    items: list[dict[str, Any]],
    recommended: list[dict[str, Any]] | None = None,
    is_personalized: bool | None = None,
) -> dict[str, Any]:
    payload = _collection_base_payload(collection, len(items))
    payload['items'] = items
    if recommended is not None:
        payload['recommended_exhibitions'] = recommended
        payload['is_personalized'] = bool(is_personalized)
    return payload


def serialize_question(question: QuizQuestion, include_answer: bool = False) -> dict[str, Any]:
    opts = {'a': question.option_a, 'b': question.option_b, 'c': question.option_c}
    payload: dict[str, Any] = {
        'id': question.pk, 'prompt': question.prompt, 'options': opts,
        'record_id': question.record_id, 'image': question.image,
    }
    if include_answer:
        payload['correct_answer'] = question.correct_answer
    return payload


def _quiz_base_payload(quiz: Quiz, questions_count: int) -> dict[str, Any]:
    return {
        'id': quiz.pk,
        'title': quiz.title,
        'description': quiz.description,
        'is_public': quiz.is_public,
        'owner': quiz.owner.username,
        'questions_count': questions_count,
        'created_at': quiz.created_at.isoformat(),
    }


def serialize_quiz_summary(
    quiz: Quiz, detail_url: str, include_private: bool = False
) -> dict[str, Any]:
    raw_count = getattr(quiz, 'questions_count', None)
    count = raw_count if isinstance(raw_count, int) else quiz.questions.count()
    payload = _quiz_base_payload(quiz, count)
    payload['url'] = detail_url
    if include_private:
        payload['share_id'] = str(quiz.share_id)
    return payload


def serialize_quiz_detail(
    quiz: Quiz, include_answer: bool = False, include_private: bool = False
) -> dict[str, Any]:
    questions = [serialize_question(q, include_answer=include_answer) for q in quiz.questions.all()]
    payload = _quiz_base_payload(quiz, len(questions))
    payload['questions'] = questions
    if include_private:
        payload['share_id'] = str(quiz.share_id)
    return payload


def serialize_assignment(assignment: QuizAssignment) -> dict[str, Any]:
    return {
        'id': assignment.pk,
        'user_id': assignment.user_id,
        'username': assignment.user.username,
        'assigned_at': assignment.assigned_at.isoformat(),
    }


def serialize_attempt(attempt: QuizAttempt) -> dict[str, Any]:
    return {
        'id': attempt.pk,
        'username': attempt.user.username,
        'score': attempt.score,
        'total_questions': attempt.total_questions,
        'submitted_at': attempt.submitted_at.isoformat(),
    }
