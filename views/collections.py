from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from explore.forms import CollectionForm
from explore.models import Collection, CollectionItem

EXHIBITIONS_PAGE_SIZE: int = 12


def _check_collection_kind_perms(user: AbstractBaseUser | AnonymousUser, kind: str) -> None:
    if kind == 'educational' and not user.has_perm('explore.create_educational'):
        raise PermissionDenied
    if kind == 'exhibition' and not user.has_perm('explore.publish_exhibition'):
        raise PermissionDenied


def _is_collection_owner(user: AbstractBaseUser | AnonymousUser, collection: Collection) -> bool:
    return user.is_authenticated and (user.pk == collection.owner_id or user.is_superuser)


def _build_collection_context(collection: Collection, is_owner: bool) -> dict[str, object]:
    enriched = [{'item': item, 'metadata': None} for item in collection.items.all()]
    is_pub_ex = collection.kind == 'exhibition' and collection.is_public
    return {
        'collection': collection,
        'is_owner': is_owner,
        'is_public_exhibition': is_pub_ex,
        'enriched_items': enriched,
        'recommended_exhibitions': [],
        'is_personalized': False,
    }


def _save_item_to_collection(request: HttpRequest, collection: Collection, record_id: str) -> None:
    CollectionItem.objects.get_or_create(
        collection=collection,
        record_id=record_id,
        defaults={
            'title': request.POST.get('title', '')[:500] or 'Χωρίς τίτλο',
            'url': f'https://www.europeana.eu/item{record_id}',
        },
    )
    messages.success(request, 'Το έκθεμα προστέθηκε στη συλλογή.')


@login_required
def collection_create(request: HttpRequest) -> HttpResponse:
    if not request.user.has_perm('explore.add_collection'):
        raise PermissionDenied
    form = CollectionForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        collection = form.save(commit=False)
        collection.owner = request.user
        _check_collection_kind_perms(request.user, collection.kind)
        if collection.is_public and collection.kind == 'personal':
            form.add_error('is_public', 'Οι προσωπικές συλλογές παραμένουν ιδιωτικές.')
        else:
            collection.save()
            messages.success(request, 'Η συλλογή δημιουργήθηκε.')
            return redirect('collection_detail', pk=collection.pk)
    return render(request, 'explore/editor.html', {'form': form, 'heading': 'Νέα συλλογή'})


def collection_detail(request: HttpRequest, pk: int) -> HttpResponse:
    collection = get_object_or_404(Collection, pk=pk)
    is_owner = _is_collection_owner(request.user, collection)
    if not collection.is_public and not is_owner:
        raise PermissionDenied
    context = _build_collection_context(collection, is_owner)
    return render(request, 'explore/collection_detail.html', context)


@login_required
@require_POST
def collection_add_item(request: HttpRequest, pk: int) -> HttpResponse:
    collection = get_object_or_404(Collection, pk=pk, owner=request.user)
    if not request.user.has_perm('explore.add_collectionitem'):
        raise PermissionDenied
    record_id = request.POST.get('record_id', '').strip()
    if not record_id.startswith('/') or len(record_id) > 512:
        messages.error(request, 'Μη έγκυρο αναγνωριστικό Europeana.')
    else:
        _save_item_to_collection(request, collection, record_id)
    return redirect('collection_detail', pk=pk)


@login_required
@require_POST
def collection_delete(request: HttpRequest, pk: int) -> HttpResponse:
    collection = get_object_or_404(Collection, pk=pk, owner=request.user)
    if not request.user.has_perm('explore.delete_collection'):
        raise PermissionDenied
    collection.delete()
    return redirect('profile')


@login_required
def exhibition_list(request: HttpRequest) -> HttpResponse:
    query = request.GET.get('q', '').strip()[:180]
    exhibitions = (
        Collection.objects.filter(kind='exhibition', is_public=True)
        .select_related('owner')
        .annotate(items_count=Count('items', distinct=True))
    )
    if query:
        exhibitions = exhibitions.filter(title__icontains=query)
    paginator = Paginator(exhibitions, EXHIBITIONS_PAGE_SIZE)
    return render(request, 'explore/exhibitions.html', {
        'page_obj': paginator.get_page(request.GET.get('page')),
        'query': query,
        'total_exhibitions': paginator.count,
    })
