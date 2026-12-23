from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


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

    def __str__(self) -> str:
        return f'{self.collection.title}: {self.title}'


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
    ANSWER_CHOICES: list[tuple[str, str]] = [('a', 'A'), ('b', 'B'), ('c', 'C')]
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    prompt = models.CharField(max_length=500)
    option_a = models.CharField(max_length=300)
    option_b = models.CharField(max_length=300)
    option_c = models.CharField(max_length=300)
    correct_answer = models.CharField(max_length=1, choices=ANSWER_CHOICES)
    record_id = models.CharField(max_length=512, blank=True, default='')
    image = models.URLField(max_length=2000, blank=True, default='')

    def __str__(self) -> str:
        return f'{self.quiz.title}: {self.prompt[:50]}'


class AuthToken(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='auth_tokens'
    )
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ['-created_at']

    def is_expired(self) -> bool:
        return self.expires_at <= timezone.now()

    def __str__(self) -> str:
        return f'AuthToken({self.user}, expires={self.expires_at:%Y-%m-%d %H:%M})'