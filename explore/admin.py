from __future__ import annotations

from django.contrib import admin

from .models import (
    Collection,
    CollectionItem,
    Favorite,
    PrivacyRequest,
    Quiz,
    QuizAssignment,
    QuizAttempt,
    QuizQuestion,
    RoleApplication,
)


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'provider', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('title', 'record_id', 'user__username', 'provider')


class CollectionItemInline(admin.TabularInline):
    model = CollectionItem
    extra = 1


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'is_public', 'created_at')
    list_filter = ('is_public', 'created_at')
    search_fields = ('title', 'description', 'owner__username')
    inlines = [CollectionItemInline]


@admin.register(CollectionItem)
class CollectionItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'collection', 'record_id', 'added_at')
    search_fields = ('title', 'record_id', 'collection__title')


class QuizQuestionInline(admin.TabularInline):
    model = QuizQuestion
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'is_public', 'created_at')
    list_filter = ('is_public', 'created_at')
    search_fields = ('title', 'owner__username')
    inlines = [QuizQuestionInline]


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ('quiz', 'prompt', 'correct_answer')
    list_filter = ('correct_answer',)
    search_fields = ('prompt', 'quiz__title')


@admin.register(QuizAssignment)
class QuizAssignmentAdmin(admin.ModelAdmin):
    list_display = ('quiz', 'user', 'assigned_at')
    search_fields = ('quiz__title', 'user__username')


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ('quiz', 'user', 'score', 'total_questions', 'submitted_at')
    list_filter = ('submitted_at',)
    search_fields = ('quiz__title', 'user__username')


@admin.register(RoleApplication)
class RoleApplicationAdmin(admin.ModelAdmin):
    list_display = ('user', 'requested_role', 'status', 'created_at')
    list_filter = ('requested_role', 'status')
    search_fields = ('user__username', 'justification')


@admin.register(PrivacyRequest)
class PrivacyRequestAdmin(admin.ModelAdmin):
    list_display = ('user', 'request_type', 'status', 'created_at')
    list_filter = ('request_type', 'status')
    search_fields = ('user__username', 'details')