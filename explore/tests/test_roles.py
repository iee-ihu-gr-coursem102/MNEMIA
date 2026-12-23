from __future__ import annotations

from django.core.management import call_command
from django.http import HttpResponse
from django.test import TestCase
from django.urls import reverse

from explore.models import Collection
from explore.tests.helpers import auth_headers, create_user_with_group, json_payload


class RoleTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('member', 'Member')
        cls.other_member = create_user_with_group('other_member', 'Member')
        cls.educator = create_user_with_group('educator', 'Educator')
        cls.curator = create_user_with_group('curator', 'Curator')

    def _post_collection(
        self, title: str, kind: str, is_public: bool, headers: dict[str, str] | None = None
    ) -> HttpResponse:
        body = json_payload({'title': title, 'kind': kind, 'is_public': is_public})
        return self.client.post(
            reverse('api_collection_list'),
            data=body,
            content_type='application/json',
            **(headers or {}),
        )

    def test_html_shells_open_and_old_post_routes_return_410(self) -> None:
        self.assertEqual(self.client.get(reverse('search')).status_code, 200)
        self.assertEqual(self.client.get(reverse('collection_create')).status_code, 200)
        self.assertEqual(self.client.post(reverse('toggle_favorite')).status_code, 410)

    def test_session_cookie_does_not_authenticate_rest_api(self) -> None:
        self.client.force_login(self.curator)
        resp = self._post_collection('No Token', 'personal', False)
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp['WWW-Authenticate'], 'Bearer')

    def test_guest_cannot_create_collection_via_api(self) -> None:
        resp = self._post_collection('Guest', 'personal', False)
        self.assertEqual(resp.status_code, 401)

    def test_member_role_restrictions_on_collections(self) -> None:
        headers = auth_headers(self.member)
        self.assertEqual(self._post_collection('School', 'educational', False, headers).status_code, 403)
        self.assertEqual(self._post_collection('Exhibition', 'exhibition', True, headers).status_code, 403)
        self.assertEqual(self._post_collection('Public Personal', 'personal', True, headers).status_code, 400)

    def test_educator_and_curator_collection_permissions(self) -> None:
        edu_headers = auth_headers(self.educator)
        self.assertEqual(self._post_collection('Lesson', 'educational', False, edu_headers).status_code, 201)
        self.assertEqual(self._post_collection('No Exhibit', 'exhibition', True, edu_headers).status_code, 403)
        cur_headers = auth_headers(self.curator)
        self.assertEqual(self._post_collection('Exhibition', 'exhibition', True, cur_headers).status_code, 201)
        self.assertTrue(Collection.objects.get(title='Exhibition').is_public)

    def test_private_collection_enforces_401_403_and_200(self) -> None:
        collection = Collection.objects.create(owner=self.member, title='Private')
        url = reverse('api_collection_detail', args=[collection.pk])
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.get(url, **auth_headers(self.other_member)).status_code, 403)
        self.assertEqual(self.client.get(url, **auth_headers(self.member)).status_code, 200)