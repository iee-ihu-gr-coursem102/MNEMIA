from __future__ import annotations

from typing import IO, Any

from django.contrib import admin
from django.contrib.auth.models import AbstractBaseUser, Group
from django.db import transaction
from django.db.models import QuerySet
from django.http import FileResponse, Http404, HttpRequest
from django.urls import URLPattern, path, reverse
from django.utils import timezone
from django.utils.html import format_html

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
    list_display = ('user', 'title', 'created_at')
    search_fields = ('user__username', 'title')


class CollectionItemInline(admin.TabularInline):
    model = CollectionItem
    extra = 0


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'kind', 'is_public')
    list_filter = ('kind', 'is_public')
    inlines = [CollectionItemInline]


class QuizQuestionInline(admin.TabularInline):
    model = QuizQuestion
    extra = 0


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'is_public')
    inlines = [QuizQuestionInline]


@admin.register(QuizAssignment)
class QuizAssignmentAdmin(admin.ModelAdmin):
    list_display = ('quiz', 'user', 'assigned_at')
    search_fields = ('quiz__title', 'user__username')


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ('quiz', 'user', 'score', 'total_questions', 'submitted_at')
    search_fields = ('quiz__title', 'user__username')


@admin.register(RoleApplication)
class RoleApplicationAdmin(admin.ModelAdmin):
    list_display = ('user', 'requested_role', 'status', 'created_at', 'reviewer', 'document_link')
    list_filter = ('status', 'requested_role')
    search_fields = ('user__username', 'full_name', 'organization')
    readonly_fields = (
        'user', 'requested_role', 'full_name', 'organization', 'explanation',
        'document_link', 'status', 'reviewer', 'reviewed_at', 'created_at',
    )
    fields = (
        'user', 'requested_role', 'full_name', 'organization', 'explanation',
        'document_link', 'status', 'reviewer', 'reviewed_at', 'review_note', 'created_at',
    )
    actions = ('approve_applications', 'reject_applications')

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return bool(request.user.is_superuser)

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return bool(request.user.is_superuser)

    def has_view_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return bool(request.user.is_superuser)

    def get_urls(self) -> list[URLPattern]:
        custom = [
            path(
                '<int:pk>/evidence/',
                self.admin_site.admin_view(self.download_evidence),
                name='explore_roleapplication_evidence',
            )
        ]
        return custom + super().get_urls()

    @admin.display(description='Βεβαίωση')
    def document_link(self, obj: RoleApplication | None) -> str:
        if not obj or not obj.pk or not obj.document:
            return 'Δεν διατηρείται'
        url = reverse('admin:explore_roleapplication_evidence', args=[obj.pk])
        return format_html('<a href="{}">Ασφαλής προβολή</a>', url)

    def _open_evidence(self, pk: int) -> tuple[RoleApplication, IO[bytes]]:
        obj = RoleApplication.objects.filter(pk=pk).first()
        if not obj or not obj.document:
            raise Http404
        try:
            return obj, obj.document.open('rb')
        except (FileNotFoundError, OSError) as exc:
            raise Http404 from exc

    def download_evidence(self, request: HttpRequest, pk: int) -> FileResponse:
        if not request.user.is_superuser:
            raise Http404
        obj, handle = self._open_evidence(pk)
        ext = obj.document.name.rsplit('.', 1)[-1]
        response = FileResponse(
            handle, as_attachment=True, filename=f'evidence_{obj.pk}.{ext}',
            content_type='application/octet-stream',
        )
        response['X-Content-Type-Options'] = 'nosniff'
        response['Cache-Control'] = 'no-store'
        return response

    def _approve_single(self, pk: int, reviewer: AbstractBaseUser) -> bool:
        with transaction.atomic():
            obj = RoleApplication.objects.select_for_update().get(pk=pk)
            if obj.status != 'pending':
                return False
            group, _ = Group.objects.get_or_create(name=obj.requested_role)
            obj.user.groups.add(group)
            obj.status, obj.reviewer, obj.reviewed_at = 'approved', reviewer, timezone.now()
            obj.save(update_fields=['status', 'reviewer', 'reviewed_at'])
        if obj.document:
            obj.document.delete(save=True)
        return True

    @admin.action(description='Έγκριση αιτήσεων και απόδοση ρόλου')
    def approve_applications(
        self, request: HttpRequest, queryset: QuerySet[RoleApplication]
    ) -> None:
        pks = queryset.filter(status='pending').values_list('pk', flat=True)
        count = sum(1 for pk in pks if self._approve_single(pk, request.user))
        self.message_user(request, f'Εγκρίθηκαν {count} αιτήσεις.')

    @admin.action(description='Απόρριψη αιτήσεων')
    def reject_applications(
        self, request: HttpRequest, queryset: QuerySet[RoleApplication]
    ) -> None:
        count = 0
        for obj in queryset.filter(status='pending'):
            obj.status, obj.reviewer, obj.reviewed_at = 'rejected', request.user, timezone.now()
            obj.save(update_fields=['status', 'reviewer', 'reviewed_at'])
            if obj.document:
                obj.document.delete(save=True)
            count += 1
        self.message_user(
            request,
            f'Απορρίφθηκαν {count} αιτήσεις. Προαιρετικά συμπλήρωσε αιτιολογία πριν την απόρριψη.',
        )


@admin.register(PrivacyRequest)
class PrivacyRequestAdmin(admin.ModelAdmin):
    list_display = ('user', 'request_type', 'status', 'created_at', 'updated_at')
    list_filter = ('request_type', 'status')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('user', 'request_type', 'details', 'created_at', 'updated_at')
    fields = ('user', 'request_type', 'details', 'status', 'admin_note', 'created_at', 'updated_at')

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_view_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return bool(request.user.is_superuser)

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return bool(request.user.is_superuser)

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return bool(request.user.is_superuser)