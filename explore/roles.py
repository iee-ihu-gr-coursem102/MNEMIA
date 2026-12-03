from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser, Group, Permission

ROLE_GUEST = 'Guest'
ROLE_MEMBER = 'Member'
ROLE_CURATOR = 'Curator'
ROLE_EDUCATOR = 'Educator'
ROLE_ADMIN = 'Admin'

ROLE_PERMISSIONS: dict[str, list[str]] = {
    ROLE_MEMBER: [],
    ROLE_CURATOR: ['publish_exhibition'],
    ROLE_EDUCATOR: ['create_educational_quiz'],
    ROLE_ADMIN: ['publish_exhibition', 'create_educational_quiz'],
}


def _fetch_permissions(codenames: list[str]) -> list[Permission]:
    if not codenames:
        return []
    return list(Permission.objects.filter(codename__in=codenames))


def ensure_roles_and_permissions() -> dict[str, int]:
    summary: dict[str, int] = {}
    for role_name, codenames in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=role_name)
        perms = _fetch_permissions(codenames)
        group.permissions.set(perms)
        summary[role_name] = len(perms)
    return summary


def user_has_role(user: AbstractBaseUser | AnonymousUser, role_name: str) -> bool:
    if not user.is_authenticated:
        return False
    return user.groups.filter(name=role_name).exists()


def is_admin(user: AbstractBaseUser | AnonymousUser) -> bool:
    if not user.is_authenticated:
        return False
    return bool(user.is_superuser or user_has_role(user, ROLE_ADMIN))


def can_publish_exhibition(user: AbstractBaseUser | AnonymousUser) -> bool:
    if not user.is_authenticated:
        return False
    return bool(is_admin(user) or user.has_perm('explore.publish_exhibition'))


def can_create_quiz(user: AbstractBaseUser | AnonymousUser) -> bool:
    if not user.is_authenticated:
        return False
    return bool(is_admin(user) or user.has_perm('explore.create_educational_quiz'))


def get_user_primary_role(user: AbstractBaseUser | AnonymousUser) -> str:
    if not user.is_authenticated:
        return ROLE_GUEST
    for role in (ROLE_ADMIN, ROLE_EDUCATOR, ROLE_CURATOR, ROLE_MEMBER):
        if role == ROLE_ADMIN and is_admin(user):
            return ROLE_ADMIN
        if user_has_role(user, role):
            return role
    return ROLE_MEMBER