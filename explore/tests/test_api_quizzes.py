from __future__ import annotations

from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from explore.models import Quiz, QuizQuestion
from explore.tests.helpers import auth_headers, create_user_with_group, json_payload


def _question_payload(record_id: str = '/9200365/parthenon') -> dict[str, str]:
    return {
        'prompt': 'Ποιοι έχτισαν τον Παρθενώνα;',
        'option_a': 'Ικτίνος & Καλλικράτης',
        'option_b': 'Φειδίας',
        'option_c': 'Πραξιτέλης',
        'correct_answer': 'a',
        'record_id': record_id,
    }


class QuizCrudApiTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        call_command('setup_roles', verbosity=0)
        cls.educator = create_user_with_group('quiz_edu', 'Educator')
        cls.other_edu = create_user_with_group('quiz_other_edu', 'Educator')
        cls.member = create_user_with_group('quiz_member', 'Member')
        cls.pub_quiz = Quiz.objects.create(owner=cls.educator, title='Δημόσιο', is_public=True)
        cls.priv_quiz = Quiz.objects.create(owner=cls.educator, title='Ιδιωτικό', is_public=False)

    def test_legacy_routes_return_410_and_editor_shells_render(self) -> None:
        q = QuizQuestion.objects.create(quiz=self.pub_quiz, **_question_payload(''))
        self.assertEqual(self.client.get(reverse('quiz_create')).status_code, 200)
        self.assertEqual(self.client.post(reverse('quiz_create')).status_code, 410)
        self.assertEqual(self.client.post(reverse('quiz_delete', args=[self.pub_quiz.pk])).status_code, 410)
        self.assertEqual(self.client.post(reverse('quiz_add_question', args=[self.pub_quiz.pk])).status_code, 410)
        edit_url = reverse('quiz_edit_question', args=[self.pub_quiz.pk, q.pk])
        self.assertEqual((self.client.get(edit_url).status_code, self.client.post(edit_url).status_code), (200, 410))
        self.assertEqual(self.client.post(reverse('quiz_delete_question', args=[self.pub_quiz.pk, q.pk])).status_code, 410)

    def test_account_exposes_quiz_permission_and_count(self) -> None:
        edu_data = self.client.get(reverse('api_account'), **auth_headers(self.educator)).json()
        self.assertTrue(edu_data['user']['permissions']['can_create_quiz'])
        self.assertEqual(edu_data['counts']['quizzes'], 2)
        mem_data = self.client.get(reverse('api_account'), **auth_headers(self.member)).json()
        self.assertFalse(mem_data['user']['permissions']['can_create_quiz'])
        self.assertEqual(mem_data['counts']['quizzes'], 0)

    def test_educator_creates_updates_and_deletes_quiz(self) -> None:
        headers = auth_headers(self.educator)
        body = json_payload({'title': 'Βυζάντιο', 'description': 'Τεστ', 'is_public': True})
        created = self.client.post(reverse('api_quiz_list'), data=body, content_type='application/json', **headers)
        self.assertEqual(created.status_code, 201)
        quiz_id: int = created.json()['id']
        detail_url = reverse('api_quiz_detail', args=[quiz_id])
        upd = json_payload({'title': 'Βυζάντιο 2', 'description': '', 'is_public': False})
        self.assertEqual(self.client.put(detail_url, data=upd, content_type='application/json', **headers).status_code, 200)
        self.assertEqual(self.client.delete(detail_url, **headers).status_code, 204)
        self.assertFalse(Quiz.objects.filter(pk=quiz_id).exists())

    def test_permissions_block_member_and_non_owner_educator(self) -> None:
        body = json_payload({'title': 'Απαγορευμένο', 'is_public': False})
        self.assertEqual(
            self.client.post(reverse('api_quiz_list'), data=body, content_type='application/json', **auth_headers(self.member)).status_code,
            403,
        )
        detail_url = reverse('api_quiz_detail', args=[self.priv_quiz.pk])
        self.assertEqual(self.client.get(detail_url).status_code, 401)
        self.assertEqual(self.client.get(detail_url, **auth_headers(self.other_edu)).status_code, 403)
        self.assertEqual(self.client.delete(detail_url, **auth_headers(self.other_edu)).status_code, 403)

    def test_public_quiz_hides_correct_answer_from_non_owners(self) -> None:
        QuizQuestion.objects.create(quiz=self.pub_quiz, **_question_payload(''))
        url = reverse('api_quiz_detail', args=[self.pub_quiz.pk])
        anon = self.client.get(url)
        self.assertEqual(anon.status_code, 200)
        self.assertNotIn('correct_answer', anon.json()['questions'][0])
        owner = self.client.get(url, **auth_headers(self.educator))
        self.assertEqual(owner.json()['questions'][0]['correct_answer'], 'a')

    @patch('explore.api.quiz_views.fetch_europeana_record_metadata', return_value={'image': 'https://example.org/p.jpg'})
    def test_question_crud_resolves_and_clears_image(self, _mock_meta: MagicMock) -> None:
        headers = auth_headers(self.educator)
        q_list = reverse('api_quiz_question_list', args=[self.pub_quiz.pk])
        created = self.client.post(q_list, data=json_payload(_question_payload()), content_type='application/json', **headers)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()['image'], 'https://example.org/p.jpg')
        q_detail = reverse('api_quiz_question_detail', args=[self.pub_quiz.pk, created.json()['id']])
        cleared = self.client.put(q_detail, data=json_payload(_question_payload('')), content_type='application/json', **headers)
        self.assertEqual((cleared.status_code, cleared.json()['question']['image']), (200, ''))
        self.assertEqual(self.client.delete(q_detail, **headers).status_code, 204)