from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser, Group, Permission
from django.db.models import QuerySet

ROLE_NAMES: tuple[str, ...] = ('Member', 'Educator', 'Curator', 'Admin')

MEMBER_PERMS: tuple[tuple[str, str], ...] = (
    ('favorite', 'add_favorite'), ('favorite', 'change_favorite'),
    ('favorite', 'delete_favorite'), ('favorite', 'view_favorite'),
    ('collection', 'add_collection'), ('collection', 'change_collection'),
    ('collection', 'delete_collection'), ('collection', 'view_collection'),
    ('collectionitem', 'add_collectionitem'), ('collectionitem', 'delete_collectionitem'),
    ('collectionitem', 'view_collectionitem'),
)

EDUCATOR_EXTRA_PERMS: tuple[tuple[str, str], ...] = (
    ('collection', 'create_educational'),
    ('quiz', 'add_quiz'), ('quiz', 'change_quiz'), ('quiz', 'delete_quiz'),
    ('quiz', 'view_quiz'), ('quiz', 'create_educational_quiz'),
    ('quizquestion', 'add_quizquestion'), ('quizquestion', 'change_quizquestion'),
    ('quizquestion', 'delete_quizquestion'), ('quizquestion', 'view_quizquestion'),
)


def _build_role_permissions(
    app_permissions: QuerySet[Permission],
) -> dict[str, list[Permission]]:
    perm_map = {(p.content_type.model, p.codename): p for p in app_permissions}
    member = [perm_map[key] for key in MEMBER_PERMS]
    educator = member + [perm_map[key] for key in EDUCATOR_EXTRA_PERMS]
    curator = member + [perm_map[('collection', 'publish_exhibition')]]
    return {
        'Member': member,
        'Educator': educator,
        'Curator': curator,
        'Admin': list(app_permissions),
    }


def configure_roles() -> None:
    """Ρυθμίζει τα δικαιώματα της εφαρμογής ανά ρόλο με ιδιοδύναμο τρόπο."""
    app_permissions = Permission.objects.filter(content_type__app_label='explore')
    for name, perms in _build_role_permissions(app_permissions).items():
        group, _ = Group.objects.get_or_create(name=name)
        group.permissions.set(perms)


def user_has_role(user: AbstractBaseUser | AnonymousUser, role_name: str) -> bool:
    if not user.is_authenticated:
        return False
    return user.groups.filter(name=role_name).exists()


def is_admin(user: AbstractBaseUser | AnonymousUser) -> bool:
    if not user.is_authenticated:
        return False
    return bool(user.is_superuser or user_has_role(user, 'Admin'))


def can_publish_exhibition(user: AbstractBaseUser | AnonymousUser) -> bool:
    if not user.is_authenticated:
        return False
    return bool(is_admin(user) or user.has_perm('explore.publish_exhibition'))


def can_create_quiz(user: AbstractBaseUser | AnonymousUser) -> bool:
    if not user.is_authenticated:
        return False
    return bool(is_admin(user) or user.has_perm('explore.create_educational_quiz'))


def role_for(user: AbstractBaseUser | AnonymousUser) -> str:
    if not user.is_authenticated:
        return 'Guest'
    if user.is_superuser or user.groups.filter(name='Admin').exists():
        return 'Admin'
    for name in ('Curator', 'Educator', 'Member'):
        if user.groups.filter(name=name).exists():
            return name
    return 'Member'