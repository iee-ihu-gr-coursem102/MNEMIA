from __future__ import annotations

from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from explore.api.auth import issue_auth_token
from explore.models import AuthToken, Collection, Favorite
from explore.tests.helpers import (
    auth_headers,
    bearer_headers,
    create_user_with_group,
    json_payload,
)

TEST_ORIGIN: str = 'http://127.0.0.1:8000'


@override_settings(MNEMIA_API_CORS_ORIGINS=[TEST_ORIGIN])
class AuthProtocolAndCrudApiTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('crud_member', 'Member', password='StrongPassword123!')

    def _create_collection(self, headers: dict[str, str], title: str) -> int:
        payload = {
            'title': title, 'description': 'Δοκιμή CRUD',
            'kind': 'personal', 'is_public': False,
        }
        created = self.client.post(
            reverse('api_collection_list'),
            data=json_payload(payload),
            content_type='application/json',
            **headers,
        )
        self.assertEqual(created.status_code, 201)
        col_id: int = created.json()['id']
        self.assertEqual(created['Location'], reverse('api_collection_detail', args=[col_id]))
        return col_id

    def _update_collection(self, headers: dict[str, str], col_id: int, title: str) -> None:
        payload = {
            'title': title, 'description': 'Νέα περιγραφή',
            'kind': 'personal', 'is_public': False,
        }
        updated = self.client.put(
            reverse('api_collection_detail', args=[col_id]),
            data=json_payload(payload),
            content_type='application/json',
            **headers,
        )
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(Collection.objects.filter(pk=col_id, title=title).exists())

    def test_cors_allowlist_and_preflight_options(self) -> None:
        url = reverse('api_search')
        allowed_resp = self.client.get(url, HTTP_ORIGIN=TEST_ORIGIN)
        self.assertEqual(allowed_resp['Access-Control-Allow-Origin'], TEST_ORIGIN)
        self.assertIn('Origin', allowed_resp['Vary'])
        self.assertIn('Location', allowed_resp['Access-Control-Expose-Headers'])

        blocked_resp = self.client.get(url, HTTP_ORIGIN='https://untrusted.example')
        self.assertNotIn('Access-Control-Allow-Origin', blocked_resp)

        opt_resp = self.client.options(url, HTTP_ORIGIN=TEST_ORIGIN)
        self.assertEqual(opt_resp.status_code, 204)
        self.assertIn('GET', opt_resp['Allow'])
        self.assertIn('Authorization', opt_resp['Access-Control-Allow-Headers'])

    def test_register_creates_user_and_rejects_duplicate(self) -> None:
        reg_url = reverse('api_auth_register')
        reg_data = {
            'username': 'new_rest_user', 'email': 'new_rest@example.org',
            'first_name': 'Μαρία', 'password': 'StrongPassword123!',
        }
        reg = self.client.post(reg_url, data=json_payload(reg_data), content_type='application/json')
        self.assertEqual(reg.status_code, 201)
        self.assertEqual(reg['Location'], '/api/v1/account/')
        self.assertEqual(reg.json()['token_type'], 'Bearer')
        dup = self.client.post(reg_url, data=json_payload(reg_data), content_type='application/json')
        self.assertEqual(dup.status_code, 409)

    def test_login_and_logout_revoke_token(self) -> None:
        login_url = reverse('api_auth_login')
        bad = self.client.post(login_url, data=json_payload({'username': 'crud_member', 'password': 'wrong'}), content_type='application/json')
        self.assertEqual(bad.status_code, 401)
        ok = self.client.post(login_url, data=json_payload({'username': 'crud_member', 'password': 'StrongPassword123!'}), content_type='application/json')
        self.assertEqual(ok.status_code, 200)
        token = ok.json()['access_token']
        logout_resp = self.client.post(reverse('api_auth_logout'), **bearer_headers(token))
        self.assertEqual((logout_resp.status_code, logout_resp.content), (204, b''))
        self.assertEqual(self.client.get(reverse('api_account'), **bearer_headers(token)).status_code, 401)

    def test_expired_token_returns_401(self) -> None:
        expired_token, _ = issue_auth_token(self.member)
        AuthToken.objects.filter(user=self.member).update(
            expires_at=timezone.now() - timedelta(seconds=10)
        )
        self.assertEqual(
            self.client.get(reverse('api_account'), **bearer_headers(expired_token)).status_code,
            401,
        )

    def test_collections_full_crud_cycle(self) -> None:
        headers = auth_headers(self.member)
        col_id = self._create_collection(headers, 'Αρχική Συλλογή')
        self._update_collection(headers, col_id, 'Ενημερωμένη Συλλογή')
        detail_url = reverse('api_collection_detail', args=[col_id])
        deleted = self.client.delete(detail_url, **headers)
        self.assertEqual((deleted.status_code, deleted.content), (204, b''))
        self.assertEqual(self.client.get(detail_url, **headers).status_code, 404)

    def test_favorites_crud_search_and_conflict(self) -> None:
        headers = auth_headers(self.member)
        url = reverse('api_favorite_list')
        body = json_payload({'record_id': '/9200365/abc', 'title': 'Παρθενώνας', 'provider': 'Ακρόπολη'})
        created = self.client.post(url, data=body, content_type='application/json', **headers)
        self.assertEqual(created.status_code, 201)
        fav_id = created.json()['id']
        self.assertEqual(self.client.post(url, data=body, content_type='application/json', **headers).status_code, 409)
        by_id = self.client.get(url, {'q': '/9200365/abc'}, **headers)
        self.assertEqual((by_id.status_code, by_id.json()['count']), (200, 1))
        self.assertEqual(self.client.delete(reverse('api_favorite_detail', args=[fav_id]), **headers).status_code, 204)
        self.assertFalse(Favorite.objects.filter(pk=fav_id).exists())

    def test_protocol_errors_405_406_415_400_and_search_validation(self) -> None:
        r405 = self.client.delete(reverse('api_auth_login'))
        self.assertEqual(r405.status_code, 405)
        self.assertIn('POST', r405['Allow'])
        self.assertEqual(self.client.get(reverse('api_search'), HTTP_ACCEPT='application/xml').status_code, 406)
        self.assertEqual(self.client.post(reverse('api_auth_login'), data='a=1', content_type='text/plain').status_code, 415)
        self.assertEqual(
            self.client.post(reverse('api_auth_login'), data='{invalid', content_type='application/json').status_code, 400
        )
        sort_resp = self.client.get(reverse('api_collection_list'), {'sort': 'nonexistent'}, **auth_headers(self.member))
        self.assertEqual(sort_resp.status_code, 400)
        self.assertEqual(self.client.get(reverse('api_search'), {'q': 'Parthenon', 'period': 'invalid'}).status_code, 400)

    @patch.dict('os.environ', {'EUROPEANA_API_KEY': 'dummy-key'})
    @patch('explore.services.europeana.requests.get')
    def test_search_pagination_and_fields_projection(self, mock_get: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'totalResults': 1,
            'items': [{'id': '/1/parthenon', 'title': ['Παρθενώνας'], 'country': ['Greece']}],
        }
        mock_get.return_value = mock_response
        resp = self.client.get(
            reverse('api_search'),
            {'q': 'Parthenon', 'limit': '5', 'offset': '0', 'fields': 'title,record_id'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['results'], [{'title': 'Παρθενώνας', 'record_id': '/1/parthenon'}])

    @override_settings(DEBUG=False)
    def test_api_404_handler_returns_json(self) -> None:
        resp = self.client.get('/api/v1/does-not-exist/')
        self.assertEqual(resp.status_code, 404)
        self.assertIn('application/json', resp['Content-Type'])