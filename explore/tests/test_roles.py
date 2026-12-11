from __future__ import annotations

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from explore.models import Collection
from explore.tests.helpers import create_user_with_group


class RoleTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('member', 'Member')
        cls.educator = create_user_with_group('educator', 'Educator')
        cls.curator = create_user_with_group('curator', 'Curator')

    def test_guest_can_access_login(self) -> None:
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)

    def test_guest_cannot_create_collection(self) -> None:
        self.assertEqual(self.client.get(reverse('collection_create')).status_code, 302)

    def test_member_cannot_create_educational(self) -> None:
        self.client.force_login(self.member)
        resp = self.client.post(
            reverse('collection_create'), {'title': 'School', 'kind': 'educational'}
        )
        self.assertEqual(resp.status_code, 403)

    def test_educator_can_create_educational_collection(self) -> None:
        self.client.force_login(self.educator)
        resp = self.client.post(
            reverse('collection_create'),
            {'title': 'School', 'kind': 'educational', 'is_public': 'on'},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Collection.objects.filter(title='School', kind='educational').exists())

    def test_curator_can_publish_exhibition(self) -> None:
        self.client.force_login(self.curator)
        resp = self.client.post(
            reverse('collection_create'),
            {'title': 'Exhibition', 'kind': 'exhibition', 'is_public': 'on'},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Collection.objects.get(title='Exhibition').is_public)

    def test_private_collection_not_public(self) -> None:
        collection = Collection.objects.create(owner=self.member, title='Private')
        url = reverse('collection_detail', args=[collection.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
