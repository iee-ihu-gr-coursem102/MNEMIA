from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from explore.models import RoleApplication
from explore.private_storage import private_document_storage
from explore.tests.helpers import auth_headers, create_user_with_group, json_payload


def _pdf_upload(name: str = 'proof.pdf', content: bytes = b'%PDF-1.4\n%test') -> SimpleUploadedFile:
    return SimpleUploadedFile(name, content, content_type='application/pdf')


def _app_payload(role: str = 'Educator', doc: SimpleUploadedFile | None = None) -> dict[str, Any]:
    return {
        'requested_role': role,
        'full_name': 'Δοκιμαστικός Χρήστης',
        'organization': 'Σχολείο',
        'explanation': 'Διδάσκω ιστορία.',
        'document': doc or _pdf_upload(),
    }


class RoleApplicationTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.member = create_user_with_group('ra_member', 'Member')
        cls.other = create_user_with_group('ra_other', 'Member')
        cls.staff = create_user_with_group('ra_staff', 'Member')
        cls.staff.is_staff = True
        cls.staff.save(update_fields=['is_staff'])
        cls.superuser = create_user_with_group('ra_admin', 'Admin')
        cls.superuser.is_staff, cls.superuser.is_superuser = True, True
        cls.superuser.save(update_fields=['is_staff', 'is_superuser'])

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self._override = override_settings(PRIVATE_DOCUMENT_ROOT=Path(self._tmpdir.name))
        self._override.enable()
        self.addCleanup(self._override.disable)

    def test_private_storage_uses_root_and_blocks_public_url(self) -> None:
        storage = private_document_storage()
        self.assertEqual(Path(storage.location).resolve(), Path(self._tmpdir.name).resolve())
        self.assertIsNone(storage.base_url)
        with self.assertRaises(ValueError):
            storage.url('role_evidence/2026/12/proof.pdf')

    def test_html_shell_renders_and_legacy_post_returns_410(self) -> None:
        url = reverse('role_application')
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url).status_code, 410)

    def test_auth_401_and_non_multipart_415_enforced(self) -> None:
        url = reverse('api_role_application_list')
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.post(url).status_code, 401)
        r415 = self.client.post(
            url, data=json_payload({'requested_role': 'Educator'}),
            content_type='application/json', **auth_headers(self.member),
        )
        self.assertEqual(r415.status_code, 415)

    def test_validation_rejects_bad_extension_signature_and_size(self) -> None:
        url = reverse('api_role_application_list')
        headers = auth_headers(self.member)
        bad_ext = _pdf_upload('proof.txt', b'%PDF-1.4')
        self.assertEqual(self.client.post(url, data=_app_payload(doc=bad_ext), **headers).status_code, 400)
        bad_sig = _pdf_upload('fake.pdf', b'not-a-pdf')
        self.assertEqual(self.client.post(url, data=_app_payload(doc=bad_sig), **headers).status_code, 400)
        too_big = _pdf_upload('big.pdf', b'%PDF-' + b'0' * (5 * 1024 * 1024))
        self.assertEqual(self.client.post(url, data=_app_payload(doc=too_big), **headers).status_code, 400)

    def test_submit_conflict_access_control_and_delete_cleanup(self) -> None:
        url = reverse('api_role_application_list')
        headers = auth_headers(self.member)
        created = self.client.post(url, data=_app_payload(), **headers)
        self.assertEqual(created.status_code, 201)
        app = RoleApplication.objects.get(pk=created.json()['id'])
        file_path = Path(self._tmpdir.name) / app.document.name
        self.assertTrue(file_path.exists())
        self.assertEqual(self.client.post(url, data=_app_payload(), **headers).status_code, 409)
        detail = reverse('api_role_application_detail', args=[app.pk])
        self.assertEqual(self.client.get(detail, **auth_headers(self.other)).status_code, 403)
        self.assertEqual(self.client.get(reverse('api_role_application_detail', args=[99999]), **headers).status_code, 404)
        self.assertEqual(self.client.delete(detail, **headers).status_code, 204)
        self.assertFalse(file_path.exists())

    def test_scope_all_restricted_to_superuser_and_account_count(self) -> None:
        self.client.post(reverse('api_role_application_list'), data=_app_payload(), **auth_headers(self.member))
        url = reverse('api_role_application_list')
        self.assertEqual(self.client.get(url, {'scope': 'all'}, **auth_headers(self.member)).status_code, 403)
        all_resp = self.client.get(url, {'scope': 'all'}, **auth_headers(self.superuser))
        self.assertEqual((all_resp.status_code, all_resp.json()['count']), (200, 1))
        acc = self.client.get(reverse('api_account'), **auth_headers(self.member)).json()
        self.assertEqual(acc['counts']['role_applications'], 1)

    def test_admin_evidence_download_gates_and_headers(self) -> None:
        created = self.client.post(reverse('api_role_application_list'), data=_app_payload(), **auth_headers(self.member))
        ev_url = reverse('admin:explore_roleapplication_evidence', args=[created.json()['id']])
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(ev_url).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(ev_url).status_code, 404)
        self.client.force_login(self.superuser)
        resp = self.client.get(ev_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['X-Content-Type-Options'], 'nosniff')
        self.assertIn('no-store', resp['Cache-Control'])
        self.assertIn('attachment;', resp['Content-Disposition'])
        resp.close()

    def _submit_app(self, role: str) -> tuple[RoleApplication, Path]:
        created = self.client.post(
            reverse('api_role_application_list'), data=_app_payload(role=role), **auth_headers(self.member)
        )
        app = RoleApplication.objects.get(pk=created.json()['id'])
        file_path = Path(self._tmpdir.name) / app.document.name
        self.assertTrue(file_path.exists())
        return app, file_path

    def test_admin_approve_grants_role_and_deletes_evidence(self) -> None:
        app, file_path = self._submit_app('Educator')
        self.assertTrue(admin.site._registry[RoleApplication]._approve_single(app.pk, self.superuser))
        app.refresh_from_db()
        self.assertEqual(app.status, 'approved')
        self.assertTrue(self.member.groups.filter(name='Educator').exists())
        self.assertFalse(file_path.exists())
        detail = reverse('api_role_application_detail', args=[app.pk])
        self.assertEqual(self.client.delete(detail, **auth_headers(self.member)).status_code, 409)

    def test_admin_reject_updates_status_and_deletes_evidence(self) -> None:
        app, file_path = self._submit_app('Curator')
        self.assertTrue(admin.site._registry[RoleApplication]._reject_single(app.pk, self.superuser))
        app.refresh_from_db()
        self.assertEqual(app.status, 'rejected')
        self.assertFalse(self.member.groups.filter(name='Curator').exists())
        self.assertFalse(file_path.exists())