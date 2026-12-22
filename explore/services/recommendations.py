from __future__ import annotations

import re

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.db.models import Count, QuerySet

from explore.models import Collection, Favorite

STOPWORDS: set[str] = {
    'από', 'για', 'την', 'τον', 'των', 'της', 'του', 'στο', 'στη', 'στην',
    'στον', 'μετά', 'περί', 'χωρίς', 'έκθεση', 'συλλογή', 'the', 'and',
    'for', 'with', 'from', 'that', 'this', 'collection', 'museum',
}


def _tokenize(text: str | None) -> set[str]:
    tokens = re.findall(r'[0-9A-Za-zΑ-Ωα-ωΆ-Ώά-ώ]{4,}', (text or '').lower())
    return {token for token in tokens if token not in STOPWORDS}


def _collect_favorite_profile(favorites: list[Favorite]) -> tuple[set[str], set[str]]:
    fav_ids = {fav.record_id for fav in favorites}
    fav_tokens: set[str] = set()
    for fav in favorites:
        fav_tokens |= _tokenize(fav.title) | _tokenize(fav.provider)
    return fav_ids, fav_tokens


def _score_exhibition(
    exhibition: Collection, fav_ids: set[str], fav_tokens: set[str]
) -> int:
    ex_items = list(exhibition.items.all())
    score = sum(3 for item in ex_items if item.record_id in fav_ids)
    if fav_tokens:
        ex_tokens = _tokenize(exhibition.title) | _tokenize(exhibition.description)
        for item in ex_items:
            ex_tokens |= _tokenize(item.title)
        score += len(fav_tokens & ex_tokens)
    return score


def _rank_exhibitions(
    candidates: list[Collection], fav_ids: set[str], fav_tokens: set[str], limit: int
) -> tuple[list[Collection], bool]:
    scored = [
        (score, ex.created_at, ex)
        for ex in candidates
        if (score := _score_exhibition(ex, fav_ids, fav_tokens)) > 0
    ]
    if not scored:
        return candidates[:limit], False
    scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in scored[:limit]], True


def _base_exhibition_qs(exclude_pk: int | None) -> QuerySet[Collection]:
    base_qs = (
        Collection.objects.filter(kind='exhibition', is_public=True)
        .select_related('owner')
        .annotate(items_count=Count('items', distinct=True))
    )
    return base_qs.exclude(pk=exclude_pk) if exclude_pk is not None else base_qs


def get_recommended_exhibitions(
    user: AbstractBaseUser | AnonymousUser,
    exclude_pk: int | None = None,
    limit: int = 4,
) -> tuple[list[Collection], bool]:
    base_qs = _base_exhibition_qs(exclude_pk)
    favorites = list(Favorite.objects.filter(user=user)) if user.is_authenticated else []
    if not favorites:
        return list(base_qs[:limit]), False
    fav_ids, fav_tokens = _collect_favorite_profile(favorites)
    return _rank_exhibitions(list(base_qs.prefetch_related('items')), fav_ids, fav_tokens, limit)