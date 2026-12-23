from __future__ import annotations

from django.contrib import admin

from .models import Collection, CollectionItem, Favorite, Quiz, QuizQuestion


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
    list_display = ('title', 'owner', 'is_public', 'created_at')
    list_filter = ('is_public',)
    search_fields = ('title', 'owner__username')
    inlines = [QuizQuestionInline]