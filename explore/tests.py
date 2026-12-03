from __future__ import annotations

from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.core.management import call_command
from django.test import TestCase

from explore.roles import (
    ROLE_ADMIN,
    ROLE_CURATOR,
    ROLE_EDUCATOR,
    ROLE_GUEST,
    ROLE_MEMBER,
    can_create_quiz,
    can_publish_exhibition,
    get_user_primary_role,
    is_admin,
)

User = get_user_model()


class RoleSetupAndPermissionsTests(TestCase):
    def test_setup_roles_is_idempotent(self) -> None:
        out = StringIO()
        call_command('setup_roles', stdout=out)
        call_command('setup_roles', stdout=out)

        self.assertEqual(Group.objects.count(), 4)
        curator = Group.objects.get(name=ROLE_CURATOR)
        educator = Group.objects.get(name=ROLE_EDUCATOR)
        admin = Group.objects.get(name=ROLE_ADMIN)

        self.assertEqual(
            list(curator.permissions.values_list('codename', flat=True)),
            ['publish_exhibition'],
        )
        self.assertEqual(
            list(educator.permissions.values_list('codename', flat=True)),
            ['create_educational_quiz'],
        )
        self.assertEqual(
            set(admin.permissions.values_list('codename', flat=True)),
            {'publish_exhibition', 'create_educational_quiz'},
        )

    def test_guest_and_member_permissions(self) -> None:
        call_command('setup_roles', stdout=StringIO())
        guest = AnonymousUser()
        member = User.objects.create_user(username='member1', password='pw')
        member.groups.add(Group.objects.get(name=ROLE_MEMBER))

        self.assertEqual(get_user_primary_role(guest), ROLE_GUEST)
        self.assertFalse(can_publish_exhibition(guest))
        self.assertFalse(can_create_quiz(guest))

        self.assertEqual(get_user_primary_role(member), ROLE_MEMBER)
        self.assertFalse(can_publish_exhibition(member))
        self.assertFalse(can_create_quiz(member))

    def test_curator_educator_and_admin_permissions(self) -> None:
        call_command('setup_roles', stdout=StringIO())
        curator = User.objects.create_user(username='curator1', password='pw')
        curator.groups.add(Group.objects.get(name=ROLE_CURATOR))

        educator = User.objects.create_user(username='educator1', password='pw')
        educator.groups.add(Group.objects.get(name=ROLE_EDUCATOR))

        admin = User.objects.create_user(username='admin1', password='pw')
        admin.groups.add(Group.objects.get(name=ROLE_ADMIN))

        self.assertTrue(can_publish_exhibition(curator))
        self.assertFalse(can_create_quiz(curator))
        self.assertTrue(can_create_quiz(educator))
        self.assertFalse(can_publish_exhibition(educator))
        self.assertTrue(is_admin(admin))
        self.assertTrue(can_publish_exhibition(admin))
        self.assertTrue(can_create_quiz(admin))