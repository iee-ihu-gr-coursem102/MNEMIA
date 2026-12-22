from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse

from explore.models import Collection, CollectionItem
from explore.services import fetch_europeana_record_metadata, get_recommended_exhibitions

from .base import BaseJsonApiView
from .serializers import (
    serialize_collection_detail,
    serialize_collection_item,
    serialize_collection_summary,
)
from .utils import (
    ApiError,
    api_json_response,
    build_list_payload,
    parse_fields_param,
    parse_json_object,
    parse_pagination,
    parse_sort_param,
    project_fields,
)
from .validators import (
    is_owner_or_admin,
    optional_bool,
    optional_str,
    parse_bool_param,
    require_bool,
    require_choice,
    require_owner_or_admin,
    require_str,
    validate_record_id,
)

COLLECTION_KINDS: set[str] = {key for key, _ in Collection.KIND_CHOICES}
COL_SORT_FIELDS: set[str] = {'created_at', 'title', 'kind', 'items_count'}
COL_FIELDS: set[str] = {
    'id', 'title', 'description', 'kind', 'kind_label',
    'is_public', 'owner', 'items_count', 'created_at', 'url',
}
ITEM_SORT_FIELDS: set[str] = {'id', 'title', 'record_id'}
ITEM_FIELDS: set[str] = {'id', 'record_id', 'title', 'url'}


def _check_kind_rules(user: AbstractBaseUser | AnonymousUser, kind: str, is_public: bool) -> None:
    if kind == 'educational' and not (user.is_superuser or user.has_perm('explore.create_educational')):
        raise ApiError('Δεν επιτρέπεται η δημιουργία εκπαιδευτικής συλλογής.', 403)
    if kind == 'exhibition' and not (user.is_superuser or user.has_perm('explore.publish_exhibition')):
        raise ApiError('Δεν επιτρέπεται η δημοσίευση δημόσιας έκθεσης.', 403)
    if kind == 'personal' and is_public:
        raise ApiError('Οι προσωπικές συλλογές παραμένουν ιδιωτικές.', 400)


def _assert_collection_visible(request: HttpRequest, collection: Collection) -> None:
    if collection.is_public or is_owner_or_admin(request.user, collection.owner_id):
        return
    if not request.user.is_authenticated:
        raise ApiError('Απαιτείται έγκυρο Bearer token για ιδιωτική συλλογή.', 401)
    raise ApiError('Δεν έχετε δικαίωμα προβολής αυτής της συλλογής.', 403)


def _get_collection(pk: int) -> Collection:
    collection = (
        Collection.objects.filter(pk=pk).select_related('owner').prefetch_related('items').first()
    )
    if collection is None:
        raise ApiError('Η συλλογή δεν βρέθηκε.', 404)
    return collection


def _base_collection_qs() -> QuerySet[Collection]:
    return Collection.objects.select_related('owner').annotate(
        items_count=Count('items', distinct=True)
    )


def _scoped_collections(request: HttpRequest) -> QuerySet[Collection]:
    scope = request.GET.get('scope', 'mine').strip().lower()
    base = _base_collection_qs()
    if scope == 'mine':
        return base.filter(owner=request.user)
    if scope == 'public':
        return base.filter(is_public=True)
    if scope == 'all':
        if not request.user.is_superuser:
            raise ApiError('Απαιτούνται δικαιώματα διαχειριστή.', 403)
        return base
    raise ApiError('Μη έγκυρη τιμή για scope (mine|public|all).', 400)


def _filter_collections(request: HttpRequest, qs: QuerySet[Collection]) -> QuerySet[Collection]:
    if kind := request.GET.get('kind', '').strip():
        if kind not in COLLECTION_KINDS:
            raise ApiError('Μη έγκυρη τιμή για kind.', 400)
        qs = qs.filter(kind=kind)
    if (is_pub := parse_bool_param(request, 'is_public')) is not None:
        if request.GET.get('scope') == 'public' and not is_pub:
            raise ApiError('Δεν επιτρέπεται προβολή ξένων ιδιωτικών συλλογών.', 403)
        qs = qs.filter(is_public=is_pub)
    if query := request.GET.get('q', '').strip()[:180]:
        qs = qs.filter(title__icontains=query)
    return qs


def _serialize_collection_row(
    request: HttpRequest, col: Collection, fields: set[str] | None = None
) -> dict[str, Any]:
    detail_url = request.build_absolute_uri(reverse('api_collection_detail', args=[col.pk]))
    data = serialize_collection_summary(col, detail_url)
    return project_fields(data, fields) if fields is not None else data


def _paginate_collections(request: HttpRequest, qs: QuerySet[Collection]) -> JsonResponse:
    sort_by = parse_sort_param(request, COL_SORT_FIELDS, '-created_at')
    fields = parse_fields_param(request, COL_FIELDS)
    limit, offset = parse_pagination(request)
    ordered = qs.order_by(sort_by, 'id')
    total = ordered.count()
    items = [_serialize_collection_row(request, c, fields) for c in ordered[offset:offset + limit]]
    return api_json_response(build_list_payload(items, total, limit, offset))


def _parse_collection_payload(request: HttpRequest, require_public: bool) -> dict[str, Any]:
    data = parse_json_object(request)
    title = require_str(data, 'title', 180)
    description = optional_str(data, 'description', 5000)
    kind = require_choice(data, 'kind', COLLECTION_KINDS)
    is_public = require_bool(data, 'is_public') if require_public else optional_bool(data, 'is_public', default=False)
    _check_kind_rules(request.user, kind, is_public)
    return {'title': title, 'description': description, 'kind': kind, 'is_public': is_public}


def _serialize_enriched_collection(request: HttpRequest, col: Collection) -> dict[str, Any]:
    is_pub_ex = col.kind == 'exhibition' and col.is_public
    enrich = is_pub_ex and parse_bool_param(request, 'enrich') is not False
    include_rec = is_pub_ex and parse_bool_param(request, 'include_recommendations') is not False
    items = [
        serialize_collection_item(it, fetch_europeana_record_metadata(it.record_id) if enrich else None)
        for it in col.items.all()
    ]
    if not include_rec:
        return serialize_collection_detail(col, items)
    recs, is_pers = get_recommended_exhibitions(request.user, exclude_pk=col.pk, limit=4)
    rec_rows = [_serialize_collection_row(request, r) for r in recs]
    return serialize_collection_detail(col, items, recommended=rec_rows, is_personalized=is_pers)


def _recommended_exhibitions_response(request: HttpRequest) -> JsonResponse:
    fields = parse_fields_param(request, COL_FIELDS)
    limit, _ = parse_pagination(request)
    recs, is_pers = get_recommended_exhibitions(request.user, limit=limit)
    items = [_serialize_collection_row(request, r, fields) for r in recs]
    payload = build_list_payload(items, len(items), limit, 0)
    payload['is_personalized'] = is_pers
    return api_json_response(payload)


def _create_collection_item(col: Collection, data: dict[str, Any]) -> CollectionItem:
    record_id = validate_record_id(data, required=True)
    title = optional_str(data, 'title', 500, default='Χωρίς τίτλο') or 'Χωρίς τίτλο'
    if CollectionItem.objects.filter(collection=col, record_id=record_id).exists():
        raise ApiError('Το έκθεμα υπάρχει ήδη στη συλλογή.', 409)
    return CollectionItem.objects.create(
        collection=col,
        record_id=record_id,
        title=title,
        url=f'https://www.europeana.eu/item{record_id}',
    )


class CollectionListApiView(BaseJsonApiView):
    """Λίστα και δημιουργία συλλογών χρήστη."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {
        'get': ('explore.view_collection',),
        'post': ('explore.add_collection',),
    }

    def get(self, request: HttpRequest) -> JsonResponse:
        qs = _filter_collections(request, _scoped_collections(request))
        return _paginate_collections(request, qs)

    def post(self, request: HttpRequest) -> JsonResponse:
        payload = _parse_collection_payload(request, require_public=False)
        col = Collection.objects.create(owner=request.user, **payload)
        location = reverse('api_collection_detail', args=[col.pk])
        return api_json_response(serialize_collection_detail(col, []), status=201, headers={'Location': location})


class CollectionDetailApiView(BaseJsonApiView):
    """Ανάκτηση, πλήρης ενημέρωση (PUT) και διαγραφή (DELETE) συλλογής."""

    http_method_names: list[str] = ['get', 'put', 'delete', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {
        'put': ('explore.change_collection',),
        'delete': ('explore.delete_collection',),
    }

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        col = _get_collection(pk)
        _assert_collection_visible(request, col)
        response = api_json_response(_serialize_enriched_collection(request, col))
        is_anon_public = col.is_public and not request.user.is_authenticated
        response['Cache-Control'] = 'public, max-age=60' if is_anon_public else 'no-store'
        return response

    def put(self, request: HttpRequest, pk: int) -> JsonResponse:
        col = _get_collection(pk)
        require_owner_or_admin(request.user, col.owner_id)
        for key, value in _parse_collection_payload(request, require_public=True).items():
            setattr(col, key, value)
        col.save(update_fields=['title', 'description', 'kind', 'is_public'])
        items = [serialize_collection_item(it) for it in col.items.all()]
        return api_json_response({'message': 'Η συλλογή ενημερώθηκε.', 'collection': serialize_collection_detail(col, items)})

    def delete(self, request: HttpRequest, pk: int) -> HttpResponse:
        col = _get_collection(pk)
        require_owner_or_admin(request.user, col.owner_id)
        col.delete()
        return HttpResponse(status=204)


class CollectionItemListApiView(BaseJsonApiView):
    """Υποπόρος στοιχείων συλλογής (GET, POST)."""

    http_method_names: list[str] = ['get', 'post', 'head', 'options']
    public_methods: tuple[str, ...] = ('GET', 'HEAD', 'OPTIONS')
    optional_auth_methods: tuple[str, ...] = ('GET',)
    required_permissions: dict[str, tuple[str, ...]] = {
        'post': ('explore.add_collectionitem',),
    }

    def get(self, request: HttpRequest, pk: int) -> JsonResponse:
        col = _get_collection(pk)
        _assert_collection_visible(request, col)
        sort_by = parse_sort_param(request, ITEM_SORT_FIELDS, 'id')
        fields = parse_fields_param(request, ITEM_FIELDS)
        limit, offset = parse_pagination(request)
        qs = col.items.all().order_by(sort_by, 'id')
        items = [project_fields(serialize_collection_item(it), fields) for it in qs[offset:offset + limit]]
        return api_json_response(build_list_payload(items, qs.count(), limit, offset))

    def post(self, request: HttpRequest, pk: int) -> JsonResponse:
        col = _get_collection(pk)
        require_owner_or_admin(request.user, col.owner_id)
        item = _create_collection_item(col, parse_json_object(request))
        location = reverse('api_collection_item_detail', args=[col.pk, item.pk])
        return api_json_response(serialize_collection_item(item), status=201, headers={'Location': location})


class CollectionItemDetailApiView(BaseJsonApiView):
    """Διαγραφή στοιχείου από συλλογή (DELETE)."""

    http_method_names: list[str] = ['delete', 'options']
    required_permissions: dict[str, tuple[str, ...]] = {
        'delete': ('explore.delete_collectionitem',),
    }

    def delete(self, request: HttpRequest, pk: int, item_pk: int) -> HttpResponse:
        col = _get_collection(pk)
        require_owner_or_admin(request.user, col.owner_id)
        item = CollectionItem.objects.filter(pk=item_pk, collection=col).first()
        if item is None:
            raise ApiError('Το στοιχείο συλλογής δεν βρέθηκε.', 404)
        item.delete()
        return HttpResponse(status=204)


class ExhibitionListApiView(BaseJsonApiView):
    """Λίστα δημόσιων εκθέσεων (απαιτεί Bearer token όπως το @login_required)."""

    http_method_names: list[str] = ['get', 'head', 'options']

    def get(self, request: HttpRequest) -> JsonResponse:
        if parse_bool_param(request, 'recommended'):
            return _recommended_exhibitions_response(request)
        qs = _base_collection_qs().filter(kind='exhibition', is_public=True)
        if query := request.GET.get('q', '').strip()[:180]:
            qs = qs.filter(title__icontains=query)
        return _paginate_collections(request, qs)