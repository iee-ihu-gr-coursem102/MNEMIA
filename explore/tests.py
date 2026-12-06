from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group, Permission
from django.core.management import call_command
from django.test import TestCase

from explore.roles import (
    EDUCATOR_EXTRA_PERMS,
    MEMBER_PERMS,
    ROLE_NAMES,
    configure_roles,
    role_for,
)

User = get_user_model()


class RoleSetupAndPermissionsTests(TestCase):
    def setUp(self) -> None:
        configure_roles()

    def test_configure_roles_is_idempotent_and_creates_all_groups(self) -> None:
        configure_roles()
        existing = set(Group.objects.values_list('name', flat=True))
        self.assertTrue(set(ROLE_NAMES).issubset(existing))

    def test_setup_roles_management_command(self) -> None:
        Group.objects.all().delete()
        call_command('setup_roles')
        self.assertEqual(Group.objects.filter(name__in=ROLE_NAMES).count(), len(ROLE_NAMES))

    def test_role_permissions_assignment(self) -> None:
        member_perms = set(
            Group.objects.get(name='Member').permissions.values_list(
                'content_type__model', 'codename'
            )
        )
        educator_perms = set(
            Group.objects.get(name='Educator').permissions.values_list(
                'content_type__model', 'codename'
            )
        )
        curator_perms = set(
            Group.objects.get(name='Curator').permissions.values_list(
                'content_type__model', 'codename'
            )
        )
        admin_count = Group.objects.get(name='Admin').permissions.count()
        total_explore_perms = Permission.objects.filter(content_type__app_label='explore').count()

        self.assertEqual(member_perms, set(MEMBER_PERMS))
        self.assertEqual(educator_perms, set(MEMBER_PERMS) | set(EDUCATOR_EXTRA_PERMS))
        self.assertEqual(
            curator_perms, set(MEMBER_PERMS) | {('collection', 'publish_exhibition')}
        )
        self.assertEqual(admin_count, total_explore_perms)

    def test_role_for_hierarchy(self) -> None:
        self.assertEqual(role_for(AnonymousUser()), 'Guest')

        user = User.objects.create_user(username='tester', password='StrongPassword123!')
        self.assertEqual(role_for(user), 'Member')

        user.groups.add(Group.objects.get(name='Educator'))
        self.assertEqual(role_for(user), 'Educator')

        user.groups.add(Group.objects.get(name='Curator'))
        self.assertEqual(role_for(user), 'Curator')

        user.groups.add(Group.objects.get(name='Admin'))
        self.assertEqual(role_for(user), 'Admin')

        superuser = User.objects.create_superuser(
            username='root', email='root@example.com', password='StrongPassword123!'
        )
        self.assertEqual(role_for(superuser), 'Admin')