from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from explore.models import Collection, CollectionItem, Favorite
from explore.tests.helpers import DEFAULT_EMPTY_META, auth_headers, create_user_with_group


def _create_exhibition(
    owner: User, title: str, description: str = '', is_public: bool = True
) -> Collection:
    return Collection.objects.create(
        owner=owner, title=title, description=description,
        kind='exhibition', is_public=is_public,
    )


def _mock_record_object() -> dict[str, Any]:
    return {
        'object': {
            'europeanaAggregation': {'edmPreview': 'https://example.org/statue.jpg'},
            'proxies': [{
                'europeanaProxy': False,
                'dcSubject': {'el': ['Γλυπτική']},
                'year': ['450 π.Χ.'],
                'dcCreator': {'el': ['Φειδίας']},
            }],
        }
    }


class ExhibitionDirectoryTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('member_view', 'Member')
        cls.curator = create_user_with_group('curator_pub', 'Curator')
        cls.pub_exhibition = _create_exhibition(
            cls.curator, 'Αρχαία Ελληνικά Αγγεία', 'Συλλογή ερυθρόμορφων αγγείων', True
        )
        cls.draft_exhibition = _create_exhibition(
            cls.curator, 'Μη Δημοσιευμένη Έκθεση', is_public=False
        )

    def test_exhibitions_html_shell_renders_and_api_requires_token(self) -> None:
        self.assertEqual(self.client.get(reverse('exhibition_list')).status_code, 200)
        api_resp = self.client.get(reverse('api_exhibition_list'))
        self.assertEqual(api_resp.status_code, 401)
        self.assertEqual(api_resp['WWW-Authenticate'], 'Bearer')

    def test_member_searches_public_exhibitions_with_sort_and_fields(self) -> None:
        response = self.client.get(
            reverse('api_exhibition_list'),
            {'q': 'Αγγεία', 'sort': 'title', 'fields': 'id,title', 'limit': '5', 'offset': '0'},
            **auth_headers(self.member),
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['count'], 1)
        self.assertEqual(payload['results'], [{'id': self.pub_exhibition.pk, 'title': 'Αρχαία Ελληνικά Αγγεία'}])

    def test_public_exhibition_cache_control_varies_by_auth(self) -> None:
        url = reverse('api_collection_detail', args=[self.pub_exhibition.pk])
        anon_resp = self.client.get(url)
        self.assertEqual(anon_resp.status_code, 200)
        self.assertEqual(anon_resp['Cache-Control'], 'public, max-age=60')

        auth_resp = self.client.get(url, **auth_headers(self.member))
        self.assertEqual(auth_resp.status_code, 200)
        self.assertEqual(auth_resp['Cache-Control'], 'no-store')


class ExhibitionDetailAndRecommendationTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('member_rec', 'Member')
        cls.curator = create_user_with_group('curator_rec', 'Curator')
        cls.exhibition_main = _create_exhibition(cls.curator, 'Κλασική Γλυπτική')
        CollectionItem.objects.create(
            collection=cls.exhibition_main,
            record_id='/9200365/test_record_1',
            title='Μαρμάρινο Άγαλμα',
            url='https://www.europeana.eu/item/9200365/test_record_1',
        )
        cls.exhibition_byz = _create_exhibition(cls.curator, 'Βυζαντινά Ψηφιδωτά', 'Μνημεία της Θεσσαλονίκης')
        cls.exhibition_pottery = _create_exhibition(cls.curator, 'Αρχαία Κεραμική', 'Ερυθρόμορφα αγγεία Αττικής')

    def setUp(self) -> None:
        cache.clear()

    @patch.dict('os.environ', {'EUROPEANA_API_KEY': 'dummy-key'})
    @patch('explore.services.europeana.requests.get')
    def test_exhibition_detail_fetches_europeana_metadata(self, mock_get: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = _mock_record_object()
        mock_get.return_value = mock_response
        resp = self.client.get(
            reverse('api_collection_detail', args=[self.exhibition_main.pk]),
            **auth_headers(self.member),
        )
        self.assertEqual(resp.status_code, 200)
        meta = resp.json()['items'][0]['metadata']
        self.assertEqual((meta['image'], meta['subject']), ('https://example.org/statue.jpg', 'Γλυπτική'))
        self.assertEqual((meta['date'], meta['creator']), ('450 π.Χ.', 'Φειδίας'))

    @patch('explore.api.collection_views.fetch_europeana_record_metadata', return_value=DEFAULT_EMPTY_META)
    def test_recommendations_fallback_when_no_favorites(self, _mock_meta: MagicMock) -> None:
        resp = self.client.get(
            reverse('api_collection_detail', args=[self.exhibition_main.pk]),
            **auth_headers(self.member),
        )
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertFalse(payload['is_personalized'])
        titles = [item['title'] for item in payload['recommended_exhibitions']]
        self.assertIn('Βυζαντινά Ψηφιδωτά', titles)

    @patch('explore.api.collection_views.fetch_europeana_record_metadata', return_value=DEFAULT_EMPTY_META)
    def test_recommendations_personalized_from_favorites(self, _mock_meta: MagicMock) -> None:
        Favorite.objects.create(
            user=self.member, record_id='/9200365/fav_byz', title='Ψηφιδωτά Θεσσαλονίκης'
        )
        resp = self.client.get(
            reverse('api_collection_detail', args=[self.exhibition_main.pk]),
            **auth_headers(self.member),
        )
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertTrue(payload['is_personalized'])
        self.assertEqual(payload['recommended_exhibitions'][0]['id'], self.exhibition_byz.pk)