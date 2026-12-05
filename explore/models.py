from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from .private_storage import private_document_storage


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mnemia_favorites'
    )
    record_id = models.CharField(max_length=512)
    title = models.CharField(max_length=500)
    image = models.URLField(max_length=2000, blank=True)
    url = models.URLField(max_length=2000, blank=True)
    provider = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'record_id'], name='unique_user_record')
        ]
        ordering = ['-created_at']

    def __str__(self) -> str:
        return self.title


class Collection(models.Model):
    KIND_CHOICES: list[tuple[str, str]] = [
        ('personal', 'Προσωπική'),
        ('educational', 'Εκπαιδευτική'),
        ('exhibition', 'Δημόσια έκθεση'),
    ]
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mnemia_collections'
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='personal')
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        permissions = [
            ('publish_exhibition', 'Can publish public exhibitions'),
            ('create_educational', 'Can create educational collections'),
        ]

    def __str__(self) -> str:
        return self.title


class CollectionItem(models.Model):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name='items')
    record_id = models.CharField(max_length=512)
    title = models.CharField(max_length=500)
    url = models.URLField(max_length=2000, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['collection', 'record_id'], name='unique_collection_record'
            )
        ]


class Quiz(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mnemia_quizzes'
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    is_public = models.BooleanField(default=False)
    share_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [('create_educational_quiz', 'Can create educational quizzes')]

    def __str__(self) -> str:
        return self.title


class QuizQuestion(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    prompt = models.CharField(max_length=500)
    option_a = models.CharField(max_length=300)
    option_b = models.CharField(max_length=300)
    option_c = models.CharField(max_length=300)
    correct_answer = models.CharField(max_length=1, choices=[('a', 'A'), ('b', 'B'), ('c', 'C')])
    record_id = models.CharField(max_length=512, blank=True, default='')
    image = models.URLField(max_length=2000, blank=True, default='')


class QuizAssignment(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='assignments')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='assigned_quizzes'
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-assigned_at']
        constraints = [
            models.UniqueConstraint(fields=['quiz', 'user'], name='unique_quiz_assignment')
        ]

    def __str__(self) -> str:
        return f'{self.user.username} -> {self.quiz.title}'


class QuizAttempt(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='attempts')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='quiz_attempts'
    )
    score = models.PositiveIntegerField()
    total_questions = models.PositiveIntegerField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self) -> str:
        return f'{self.user.username} - {self.quiz.title}: {self.score}/{self.total_questions}'


class RoleApplication(models.Model):
    ROLE_CHOICES: list[tuple[str, str]] = [('Educator', 'Educator'), ('Curator', 'Curator')]
    STATUS_CHOICES: list[tuple[str, str]] = [
        ('pending', 'Σε αναμονή'),
        ('approved', 'Εγκρίθηκε'),
        ('rejected', 'Απορρίφθηκε'),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='role_applications'
    )
    requested_role = models.CharField(max_length=12, choices=ROLE_CHOICES)
    full_name = models.CharField(max_length=180)
    organization = models.CharField(max_length=200, blank=True)
    explanation = models.TextField(max_length=2000)
    document = models.FileField(
        storage=private_document_storage, upload_to='role_evidence/%Y/%m/', max_length=250
    )
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='pending')
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='reviewed_role_applications',
    )
    review_note = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'requested_role'],
                condition=models.Q(status='pending'),
                name='one_pending_role_request',
            )
        ]

    def __str__(self) -> str:
        return f'{self.user} – {self.requested_role} ({self.status})'


class PrivacyRequest(models.Model):
    TYPE_CHOICES: list[tuple[str, str]] = [
        ('access', 'Αίτημα πρόσβασης'),
        ('rectification', 'Διόρθωση'),
        ('erasure', 'Διαγραφή λογαριασμού'),
        ('other', 'Άλλο αίτημα'),
    ]
    STATUS_CHOICES: list[tuple[str, str]] = [
        ('pending', 'Εκκρεμεί'),
        ('in_progress', 'Υπό εξέταση'),
        ('completed', 'Ολοκληρώθηκε'),
        ('rejected', 'Απορρίφθηκε'),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='privacy_requests'
    )
    request_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    details = models.TextField(max_length=2000, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    admin_note = models.TextField(blank=True, max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.user} - {self.get_request_type_display()} - {self.status}'