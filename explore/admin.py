from __future__ import annotations

from django.contrib import admin

from .models import Collection, CollectionItem, Favorite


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