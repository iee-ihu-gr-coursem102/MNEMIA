from __future__ import annotations

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from explore.models import Collection, CollectionItem
from explore.tests.helpers import create_user_with_group


class ExhibitionDirectoryTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('member_view', 'Member')
        cls.curator = create_user_with_group('curator_pub', 'Curator')
        cls.pub_exhibition = Collection.objects.create(
            owner=cls.curator,
            title='Αρχαία Ελληνικά Αγγεία',
            description='Συλλογή ερυθρόμορφων αγγείων',
            kind='exhibition',
            is_public=True,
        )
        cls.draft_exhibition = Collection.objects.create(
            owner=cls.curator,
            title='Μη Δημοσιευμένη Έκθεση',
            kind='exhibition',
            is_public=False,
        )
        CollectionItem.objects.create(
            collection=cls.pub_exhibition,
            record_id='/9200365/test_record_1',
            title='Μαρμάρινο Άγαλμα',
            url='https://www.europeana.eu/item/9200365/test_record_1',
        )

    def test_guest_redirected_from_exhibitions(self) -> None:
        self.assertEqual(self.client.get(reverse('exhibition_list')).status_code, 302)

    def test_member_searches_public_exhibitions_by_title(self) -> None:
        self.client.force_login(self.member)
        response = self.client.get(reverse('exhibition_list'), {'q': 'Αγγεία'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Αρχαία Ελληνικά Αγγεία')
        self.assertNotContains(response, 'Μη Δημοσιευμένη Έκθεση')

    def test_member_can_open_public_exhibition_detail_with_items(self) -> None:
        self.client.force_login(self.member)
        resp = self.client.get(reverse('collection_detail', args=[self.pub_exhibition.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Μαρμάρινο Άγαλμα')
        self.assertIsNone(resp.context['enriched_items'][0]['metadata'])
        self.assertEqual(resp.context['recommended_exhibitions'], [])
        self.assertFalse(resp.context['is_personalized'])

    def test_guest_cannot_open_draft_exhibition(self) -> None:
        resp = self.client.get(reverse('collection_detail', args=[self.draft_exhibition.pk]))
        self.assertEqual(resp.status_code, 403)
