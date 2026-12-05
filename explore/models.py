from __future__ import annotations

from django.conf import settings
from django.db import models

from .private_storage import private_document_storage

class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorites'
    )
    record_id = models.CharField(max_length=512)
    title = models.CharField(max_length=500)
    image = models.URLField(max_length=2000, blank=True)
    url = models.URLField(max_length=2000, blank=True)
    provider = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'record_id'], name='unique_user_favorite_record'
            )
        ]

    def __str__(self) -> str:
        return f'{self.user.username}: {self.title}'


class Collection(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='collections'
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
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
    collection = models.ForeignKey(
        Collection, on_delete=models.CASCADE, related_name='items'
    )
    record_id = models.CharField(max_length=512)
    title = models.CharField(max_length=500)
    notes = models.TextField(blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-added_at']
        constraints = [
            models.UniqueConstraint(
                fields=['collection', 'record_id'], name='unique_collection_record'
            )
        ]

    def __str__(self) -> str:
        return f'{self.collection.title} — {self.title}'


class Quiz(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mnemia_quizzes'
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        permissions = [('create_educational_quiz', 'Can create educational quizzes')]

    def __str__(self) -> str:
        return self.title


class QuizQuestion(models.Model):
    ANSWER_CHOICES = [('a', 'A'), ('b', 'B'), ('c', 'C')]

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    prompt = models.TextField()
    option_a = models.CharField(max_length=255)
    option_b = models.CharField(max_length=255)
    option_c = models.CharField(max_length=255)
    correct_answer = models.CharField(max_length=1, choices=ANSWER_CHOICES)
    record_id = models.CharField(max_length=512, blank=True)
    image = models.URLField(max_length=2000, blank=True)

    def __str__(self) -> str:
        return f'{self.quiz.title}: {self.prompt[:50]}'


class QuizAssignment(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='assignments')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='quiz_assignments'
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['quiz', 'user'], name='unique_quiz_user_assignment'
            )
        ]

    def __str__(self) -> str:
        return f'{self.quiz.title} -> {self.user.username}'


class QuizAttempt(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='attempts')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='quiz_attempts'
    )
    score = models.PositiveIntegerField(default=0)
    total_questions = models.PositiveIntegerField(default=0)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self) -> str:
        return f'{self.user.username} — {self.quiz.title} ({self.score}/{self.total_questions})'


class RoleApplication(models.Model):
    ROLE_CHOICES = [('Curator', 'Curator'), ('Educator', 'Educator')]
    STATUS_CHOICES = [
        ('pending', 'Εκκρεμής'),
        ('approved', 'Εγκεκριμένη'),
        ('rejected', 'Απορριφθείσα'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='role_applications'
    )
    requested_role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    justification = models.TextField()
    document = models.FileField(                         
        storage=private_document_storage,
        upload_to='role_applications/',
        blank=True,
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.user.username} ({self.requested_role} - {self.status})'


class PrivacyRequest(models.Model):
    TYPE_CHOICES = [
        ('access', 'Πρόσβαση δεδομένων'),
        ('rectification', 'Διόρθωση δεδομένων'),
        ('erasure', 'Διαγραφή δεδομένων'),
    ]
    STATUS_CHOICES = [('open', 'Ανοιχτό'), ('completed', 'Ολοκληρωμένο')]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='privacy_requests'
    )
    request_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.user.username} — {self.request_type} ({self.status})'