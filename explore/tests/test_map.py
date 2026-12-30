from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import requests
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from explore.models import Collection, CollectionItem
from explore.services import build_map_point, build_map_point_from_object, find_coordinates
from explore.tests.helpers import auth_headers, create_user_with_group


def _sample_item(record_id: str = '/1/parthenon') -> dict[str, Any]:
    return {
        'id': record_id,
        'title': ['Παρθενώνας'],
        'dcDescription': ['Αρχαίος ναός στην Ακρόπολη.'],
        'dataProvider': ['Εθνικό Μουσείο'],
        'country': ['Greece'],
        'edmPreview': ['https://example.org/parthenon.jpg'],
        'edmPlaceLatitude': ['37.9715'],
        'edmPlaceLongitude': ['23.7257'],
    }


def _sample_record_object() -> dict[str, Any]:
    return {
        'places': [{'latitude': 37.9715, 'longitude': 23.7257}],
        'europeanaAggregation': {'edmPreview': 'https://example.org/obj.jpg', 'edmCountry': ['Greece']},
        'aggregations': [{'edmDataProvider': {'en': ['Acropolis Museum']}, 'edmCountry': ['Greece']}],
        'proxies': [{'europeanaProxy': False, 'dcTitle': {'el': ['Κόρη']}, 'dcDescription': {'el': ['Άγαλμα']}}],
    }


class MapCoordinateExtractionTests(TestCase):
    def test_find_coordinates_nested_and_zero_allowed(self) -> None:
        nested = {'places': [{'edmPlaceLatitude': ['37.9715'], 'edmPlaceLongitude': ['23.7257']}]}
        self.assertEqual(find_coordinates(nested), (37.9715, 23.7257))
        self.assertEqual(find_coordinates({'lat': 0.0, 'lng': 0.0}), (0.0, 0.0))

    def test_find_coordinates_rejects_invalid_and_non_finite(self) -> None:
        for bad in (
            {'lat': 91.0, 'lon': 23.7}, {'lat': 37.0, 'lon': -181.0},
            {'lat': float('nan'), 'lon': 23.7}, {'lat': float('inf'), 'lon': 23.7},
            {'lat': True, 'lon': False}, {'lat': 'abc', 'lon': '23.7'},
            {'lat': 37.9}, {},
        ):
            self.assertIsNone(find_coordinates(bad))

    def test_build_map_point_schema_and_safety(self) -> None:
        pt = build_map_point(_sample_item())
        assert pt is not None
        self.assertEqual((pt['lat'], pt['lon'], pt['lng']), (37.9715, 23.7257, 23.7257))
        self.assertEqual((pt['title'], pt['description']), ('Παρθενώνας', 'Αρχαίος ναός στην Ακρόπολη.'))
        self.assertEqual(pt['image'], 'https://example.org/parthenon.jpg')
        bad_id = {**_sample_item(), 'id': 'invalid'}
        bad_img = {**_sample_item(), 'edmPreview': ['http://insecure.example/x.jpg']}
        self.assertIsNone(build_map_point(bad_id))
        self.assertEqual(build_map_point(bad_img)['image'], '')

    def test_build_map_point_from_object(self) -> None:
        pt = build_map_point_from_object('/2/kore', _sample_record_object(), 'Fallback')
        assert pt is not None
        self.assertEqual((pt['title'], pt['description'], pt['provider']), ('Κόρη', 'Άγαλμα', 'Acropolis Museum'))
        self.assertEqual((pt['lat'], pt['lng'], pt['country']), (37.9715, 23.7257, 'Greece'))


class MapViewsAndApiTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('map_member', 'Member')
        cls.other = create_user_with_group('map_other', 'Member')
        cls.curator = create_user_with_group('map_curator', 'Curator')
        cls.pub_col = Collection.objects.create(owner=cls.curator, title='Έκθεση', kind='exhibition', is_public=True)
        cls.priv_col = Collection.objects.create(owner=cls.member, title='Ιδιωτική', kind='personal', is_public=False)
        CollectionItem.objects.create(collection=cls.pub_col, record_id='/2/kore', title='Κόρη')
        CollectionItem.objects.create(collection=cls.pub_col, record_id='/2/no-geo', title='Χωρίς θέση')

    def setUp(self) -> None:
        cache.clear()

    def test_map_html_shell_and_legacy_410(self) -> None:
        page = self.client.get(reverse('cultural_map'))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'api/v1/map/points/')
        legacy = self.client.get(reverse('map_points'))
        self.assertEqual(legacy.status_code, 410)
        self.assertIn('/api/v1/map/points/', legacy.json()['error'])

    def test_empty_query_and_validation_errors(self) -> None:
        url = reverse('api_map_points')
        empty = self.client.get(url, {'q': '   '})
        self.assertEqual((empty.status_code, empty.json()['points']), (200, []))
        self.assertEqual(self.client.get(url, {'country': 'Mars'}).status_code, 400)
        self.assertEqual(self.client.get(url, {'fields': 'bad_field'}).status_code, 400)
        self.assertEqual(self.client.get(url, {'collection_id': 'abc'}).status_code, 400)
        self.assertEqual(self.client.get(url, {'offset': '10001'}).status_code, 400)

    @patch.dict('os.environ', {'EUROPEANA_API_KEY': ''})
    def test_missing_api_key_returns_503(self) -> None:
        resp = self.client.get(reverse('api_map_points'), {'q': 'Athens'})
        self.assertEqual(resp.status_code, 503)

    @patch.dict('os.environ', {'EUROPEANA_API_KEY': 'test-key'})
    @patch('explore.services.europeana.requests.get')
    def test_search_points_filters_cache_and_upstream_errors(self, mock_get: MagicMock) -> None:
        ok_resp = MagicMock()
        ok_resp.json.return_value = {'items': [_sample_item(), {'id': '/1/x', 'title': ['Χωρίς']}]}
        mock_get.return_value = ok_resp
        url = reverse('api_map_points')
        resp = self.client.get(url, {'q': 'Athens', 'country': 'Greece', 'fields': 'lat,lng,title'})
        self.assertEqual((resp.status_code, resp['Cache-Control']), (200, 'public, max-age=300'))
        self.assertEqual((resp.json()['count'], resp.json()['checked']), (1, 2))
        self.assertEqual(set(resp.json()['points'][0].keys()), {'lat', 'lng', 'title'})
        mock_get.side_effect = requests.Timeout('slow')
        self.assertEqual(self.client.get(url, {'q': 'Athens'}).status_code, 504)
        mock_get.side_effect = requests.RequestException('boom')
        self.assertEqual(self.client.get(url, {'q': 'Athens'}).status_code, 502)

    @patch.dict('os.environ', {'EUROPEANA_API_KEY': 'test-key'})
    @patch('explore.services.europeana.EuropeanaClient.fetch_record_object')
    def test_collection_points_access_and_filtering(self, mock_fetch: MagicMock) -> None:
        url = reverse('api_map_points')
        self.assertEqual(self.client.get(url, {'collection_id': 99999}).status_code, 404)
        self.assertEqual(self.client.get(url, {'collection_id': self.priv_col.pk}).status_code, 401)
        self.assertEqual(
            self.client.get(url, {'collection_id': self.priv_col.pk}, **auth_headers(self.other)).status_code, 403
        )
        mock_fetch.side_effect = lambda rid: _sample_record_object() if rid == '/2/kore' else {'proxies': []}
        ok = self.client.get(url, {'collection_id': self.pub_col.pk})
        self.assertEqual((ok.status_code, ok.json()['count'], ok.json()['checked']), (200, 1, 2))
        self.assertEqual(ok['Cache-Control'], 'public, max-age=300')
        auth_ok = self.client.get(url, {'collection_id': self.pub_col.pk}, **auth_headers(self.member))
        self.assertEqual(auth_ok['Cache-Control'], 'no-store')
