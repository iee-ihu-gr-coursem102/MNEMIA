from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

import requests
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from explore.models import Quiz, QuizAssignment, QuizAttempt, QuizQuestion
from explore.services.quiz_generator import _build_question, _collect_questions
from explore.tests.helpers import auth_headers, create_user_with_group, json_payload


def _europeana_sample() -> dict[str, list[dict[str, object]]]:
    return {
        'items': [
            {
                'id': '/1/a', 'title': ['Αμφορέας'], 'dataProvider': ['Εθνικό Μουσείο'],
                'country': ['Greece'], 'edmPreview': ['https://example.org/a.jpg'],
            },
            {'id': '/1/b', 'title': ['Κρατήρας'], 'dataProvider': ['Λούβρο'], 'country': ['France']},
            {'id': '/1/c', 'title': ['Κύλικα'], 'dataProvider': ['Μουσείο Ακρόπολης'], 'country': ['Greece']},
        ]
    }


class QuizExtendedApiTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.edu = create_user_with_group('qx_edu', 'Educator')
        cls.other_edu = create_user_with_group('qx_other_edu', 'Educator')
        cls.member = create_user_with_group('qx_member', 'Member')
        cls.outsider = create_user_with_group('qx_outsider', 'Member')
        cls.admin = create_user_with_group('qx_admin', 'Admin')
        cls.admin.is_superuser = True
        cls.admin.save(update_fields=['is_superuser'])
        cls.pub_quiz = Quiz.objects.create(owner=cls.edu, title='Δημόσιο', is_public=True)
        cls.priv_quiz = Quiz.objects.create(owner=cls.edu, title='Ιδιωτικό', is_public=False)
        cls.q1 = QuizQuestion.objects.create(quiz=cls.pub_quiz, prompt='Ερ1', option_a='A', option_b='B', option_c='C', correct_answer='a')
        cls.q2 = QuizQuestion.objects.create(quiz=cls.priv_quiz, prompt='Ερ2', option_a='A', option_b='B', option_c='C', correct_answer='b')

    def test_legacy_extended_routes_return_410(self) -> None:
        for name in ('quiz_generate_questions', 'quiz_assign_user', 'quiz_submit', 'quiz_regenerate_share_id'):
            self.assertEqual(self.client.post(reverse(name, args=[self.pub_quiz.pk])).status_code, 410)

    def test_share_get_download_headers_and_regenerate(self) -> None:
        old_id = self.pub_quiz.share_id
        resp = self.client.get(reverse('api_quiz_share', args=[old_id]), {'download': '1'})
        self.assertEqual((resp.status_code, resp['X-Content-Type-Options']), (200, 'nosniff'))
        self.assertIn('attachment;', resp['Content-Disposition'])
        self.assertEqual(resp['Cache-Control'], 'no-store')
        self.assertNotIn('correct_answer', resp.json()['questions'][0])
        regen_url = reverse('api_quiz_share_regenerate', args=[self.pub_quiz.pk])
        self.assertEqual(self.client.put(regen_url, **auth_headers(self.other_edu)).status_code, 403)
        regen = self.client.put(regen_url, **auth_headers(self.edu))
        self.assertEqual(regen.status_code, 200)
        self.assertNotEqual(regen.json()['share_id'], str(old_id))
        self.assertEqual(self.client.get(reverse('api_quiz_share', args=[old_id])).status_code, 404)
        self.assertEqual(self.client.get(reverse('api_quiz_share', args=[uuid.uuid4()])).status_code, 404)

    def test_share_id_hidden_from_non_owners(self) -> None:
        url = reverse('api_quiz_detail', args=[self.pub_quiz.pk])
        self.assertNotIn('share_id', self.client.get(url).json())
        self.assertIn('share_id', self.client.get(url, **auth_headers(self.edu)).json())

    @patch('explore.services.quiz_generator.EuropeanaClient')
    def test_generate_questions_success_and_location(self, mock_gen: MagicMock) -> None:
        url = reverse('api_quiz_question_generate', args=[self.pub_quiz.pk])
        body = json_payload({'q': 'parthenon', 'count': 2})
        self.assertEqual(self.client.post(url, data=body, content_type='application/json', **auth_headers(self.member)).status_code, 403)
        mock_gen.return_value.api_key = 'test-key'
        mock_gen.return_value.search_raw.return_value = _europeana_sample()
        ok = self.client.post(url, data=body, content_type='application/json', **auth_headers(self.edu))
        self.assertEqual((ok.status_code, ok.json()['count']), (201, 2))
        self.assertEqual(ok['Location'], reverse('api_quiz_question_list', args=[self.pub_quiz.pk]))

    @patch('explore.services.quiz_generator.EuropeanaClient')
    def test_generate_questions_errors_503_504_502(self, mock_gen: MagicMock) -> None:
        url = reverse('api_quiz_question_generate', args=[self.pub_quiz.pk])
        body = json_payload({'q': 'parthenon', 'count': 2})
        hdr = auth_headers(self.edu)
        mock_gen.return_value.api_key = ''
        self.assertEqual(self.client.post(url, data=body, content_type='application/json', **hdr).status_code, 503)
        mock_gen.return_value.api_key = 'test-key'
        mock_gen.return_value.search_raw.side_effect = requests.Timeout('slow')
        self.assertEqual(self.client.post(url, data=body, content_type='application/json', **hdr).status_code, 504)
        mock_gen.return_value.search_raw.side_effect = requests.RequestException('boom')
        self.assertEqual(self.client.post(url, data=body, content_type='application/json', **hdr).status_code, 502)

    @patch('explore.services.quiz_generator.EuropeanaClient')
    def test_generate_questions_empty_404_and_insufficient_422(self, mock_gen: MagicMock) -> None:
        url = reverse('api_quiz_question_generate', args=[self.pub_quiz.pk])
        body = json_payload({'q': 'parthenon', 'count': 2})
        hdr = auth_headers(self.edu)
        mock_gen.return_value.api_key = 'test-key'
        mock_gen.return_value.search_raw.return_value = {'items': []}
        self.assertEqual(self.client.post(url, data=body, content_type='application/json', **hdr).status_code, 404)
        mock_gen.return_value.search_raw.return_value = {'items': [{'id': '/1/x', 'title': ['Μόνο']}]}
        self.assertEqual(self.client.post(url, data=body, content_type='application/json', **hdr).status_code, 422)
        for bad_count in (0, 6):
            bad_body = json_payload({'q': 'parthenon', 'count': bad_count})
            self.assertEqual(self.client.post(url, data=bad_body, content_type='application/json', **hdr).status_code, 400)

    def test_assignment_validation_and_case_insensitive(self) -> None:
        url = reverse('api_quiz_assignment_list', args=[self.priv_quiz.pk])
        hdr = auth_headers(self.edu)
        self.assertEqual(self.client.post(url, data=json_payload({'username': 'ghost'}), content_type='application/json', **hdr).status_code, 404)
        self.assertEqual(self.client.post(url, data=json_payload({'username': self.edu.username}), content_type='application/json', **hdr).status_code, 400)
        created = self.client.post(url, data=json_payload({'username': self.member.username.upper()}), content_type='application/json', **hdr)
        self.assertEqual(created.status_code, 201)
        self.assertIn('Location', created)
        self.assertEqual(self.client.post(url, data=json_payload({'username': self.member.username}), content_type='application/json', **hdr).status_code, 409)
        self.assertEqual(self.client.get(url, **auth_headers(self.member)).status_code, 403)
        self.assertEqual(self.client.post(url, data=json_payload({'username': self.outsider.username}), content_type='application/json', **auth_headers(self.member)).status_code, 403)

    def test_assignment_visibility_account_and_revoke(self) -> None:
        assignment = QuizAssignment.objects.create(quiz=self.priv_quiz, user=self.member)
        detail_url = reverse('api_quiz_detail', args=[self.priv_quiz.pk])
        mem_hdr = auth_headers(self.member)
        self.assertEqual(self.client.get(detail_url, **mem_hdr).status_code, 200)
        acc = self.client.get(reverse('api_account'), **mem_hdr).json()
        self.assertEqual((acc['counts']['assigned_quizzes'], len(acc['assigned_quizzes'])), (1, 1))
        entry = acc['assigned_quizzes'][0]
        self.assertEqual((entry['id'], entry['quiz_id']), (self.priv_quiz.pk, self.priv_quiz.pk))
        self.assertIn('assigned_at', entry)
        self.assertNotIn('share_id', entry)
        del_url = reverse('api_quiz_assignment_detail', args=[self.priv_quiz.pk, assignment.pk])
        self.assertEqual(self.client.delete(del_url, **auth_headers(self.edu)).status_code, 204)
        self.assertEqual(self.client.get(detail_url, **mem_hdr).status_code, 403)

    def test_assignment_scopes_auth_and_superuser(self) -> None:
        QuizAssignment.objects.create(quiz=self.priv_quiz, user=self.member)
        list_url = reverse('api_quiz_list')
        self.assertEqual(self.client.get(list_url, {'scope': 'assigned'}).status_code, 401)
        self.assertEqual(self.client.get(list_url, {'scope': 'all'}).status_code, 401)
        self.assertEqual(self.client.get(list_url, {'scope': 'all'}, **auth_headers(self.member)).status_code, 403)
        self.assertEqual(self.client.get(list_url, {'scope': 'assigned'}, **auth_headers(self.member)).json()['count'], 1)
        self.assertEqual(self.client.get(list_url, {'scope': 'all'}, **auth_headers(self.admin)).json()['count'], 2)

    def test_attempts_access_validation_and_scoring(self) -> None:
        QuizAssignment.objects.create(quiz=self.priv_quiz, user=self.member)
        url = reverse('api_quiz_attempt_list', args=[self.priv_quiz.pk])
        self.assertEqual((self.client.get(url).status_code, self.client.post(url).status_code), (401, 401))
        self.assertEqual(self.client.get(reverse('api_quiz_share', args=[self.priv_quiz.share_id])).status_code, 200)
        self.assertEqual(self.client.post(url, data=json_payload({'answers': {}}), content_type='application/json', **auth_headers(self.outsider)).status_code, 403)
        bad_val = self.client.post(url, data=json_payload({'answers': {str(self.q2.pk): 'z'}}), content_type='application/json', **auth_headers(self.member))
        bad_id = self.client.post(url, data=json_payload({'answers': {'999999': 'a'}}), content_type='application/json', **auth_headers(self.member))
        self.assertEqual((bad_val.status_code, bad_id.status_code), (400, 400))
        ok = self.client.post(url, data=json_payload({'answers': {str(self.q2.pk): 'b'}}), content_type='application/json', **auth_headers(self.member))
        self.assertEqual((ok.status_code, ok.json()['score'], ok.json()['total_questions']), (201, 1, 1))
        self.assertEqual(ok['Location'], url)
        self.assertEqual((self.client.get(url, **auth_headers(self.member)).json()['count'], QuizAttempt.objects.count()), (1, 1))

    def test_empty_quiz_and_generator_purity(self) -> None:
        empty = Quiz.objects.create(owner=self.edu, title='Κενό', is_public=True)
        resp = self.client.post(reverse('api_quiz_attempt_list', args=[empty.pk]), data=json_payload({'answers': {}}), content_type='application/json', **auth_headers(self.member))
        self.assertEqual(resp.status_code, 400)
        prefix = 'A' * 300
        item = {'title': ['Τεκμήριο'], 'dataProvider': [prefix + '1'], 'country': ['Greece']}
        self.assertIsNone(_build_question(item, {prefix + '1', prefix + '2', prefix + '3'}, set(), 0))
        items = list(_europeana_sample()['items'])
        snapshot = [it['id'] for it in items]
        _collect_questions(items, 2)
        self.assertEqual([it['id'] for it in items], snapshot)
