from __future__ import annotations

import random
from typing import Any

import requests

from .europeana import EuropeanaClient, first_text

FALLBACK_COUNTRIES: list[str] = [
    'Greece', 'Italy', 'France', 'Germany', 'Spain',
    'Netherlands', 'United Kingdom', 'Austria', 'Belgium',
]


def _extract_pools(items: list[dict[str, Any]]) -> tuple[set[str], set[str]]:
    providers = {prov for it in items if (prov := first_text(it.get('dataProvider')))}
    countries = {ctry for it in items if (ctry := first_text(it.get('country')))}
    return providers, countries | set(FALLBACK_COUNTRIES)


def _distinct_distractors(pool: set[str], correct: str) -> list[str]:
    correct_key = correct[:300]
    seen: dict[str, str] = {}
    for val in pool:
        key = val[:300]
        if key != correct_key and key not in seen:
            seen[key] = val
    return list(seen.values())


def _question_media(item: dict[str, Any]) -> tuple[str, str]:
    record_id = first_text(item.get('id'))
    preview = first_text(item.get('edmPreview'))
    safe_id = record_id[:512] if record_id.startswith('/') else ''
    safe_img = preview[:2000] if preview.startswith('https://') else ''
    return safe_id, safe_img


def _format_question(
    prompt: str, correct: str, distractors: list[str], item: dict[str, Any]
) -> dict[str, str]:
    choices = [(correct[:300], True), (distractors[0][:300], False), (distractors[1][:300], False)]
    random.shuffle(choices)
    correct_key = ('a', 'b', 'c')[next(i for i, (_, ok) in enumerate(choices) if ok)]
    record_id, image = _question_media(item)
    return {
        'prompt': prompt[:500], 'correct_answer': correct_key,
        'option_a': choices[0][0], 'option_b': choices[1][0], 'option_c': choices[2][0],
        'record_id': record_id, 'image': image,
    }


def _build_question(
    item: dict[str, Any], providers: set[str], countries: set[str], idx: int
) -> dict[str, str] | None:
    short_title = first_text(item.get('title'))[:160]
    provider, country = first_text(item.get('dataProvider')), first_text(item.get('country'))
    other_prov = _distinct_distractors(providers, provider) if provider else []
    other_ctry = _distinct_distractors(countries, country) if country else []
    if provider and len(other_prov) >= 2 and (idx % 2 == 0 or not country):
        prompt = f'Ποιος πολιτιστικός φορέας/πάροχος διαθέτει το τεκμήριο «{short_title}»;'
        return _format_question(prompt, provider, random.sample(other_prov, 2), item)
    if country and len(other_ctry) >= 2:
        prompt = f'Από ποια χώρα προέρχεται το τεκμήριο «{short_title}»;'
        return _format_question(prompt, country, random.sample(other_ctry, 2), item)
    return None


def _collect_questions(items: list[dict[str, Any]], count: int) -> list[dict[str, str]]:
    providers, countries = _extract_pools(items)
    shuffled = list(items)
    random.shuffle(shuffled)
    generated: list[dict[str, str]] = []
    used_titles: set[str] = set()
    for item in shuffled:
        title = first_text(item.get('title'))
        if len(generated) >= count or not title or title in used_titles:
            continue
        if question := _build_question(item, providers, countries, len(generated)):
            generated.append(question)
            used_titles.add(title)
    return generated


def _fetch_europeana_items(query: str) -> tuple[list[dict[str, Any]], str | None, int]:
    client = EuropeanaClient(timeout=15)
    if not client.api_key:
        return [], 'Δεν έχει οριστεί το EUROPEANA_API_KEY στο αρχείο .env.', 503
    try:
        params: dict[str, Any] = {'query': query, 'rows': 30, 'profile': 'standard'}
        items: list[dict[str, Any]] = client.search_raw(params).get('items', [])
    except requests.Timeout:
        return [], 'Η Europeana καθυστέρησε να απαντήσει.', 504
    except (requests.RequestException, ValueError, TypeError):
        return [], 'Αποτυχία επικοινωνίας με το Europeana API.', 502
    if not items:
        return [], 'Δεν βρέθηκαν τεκμήρια στη Europeana για αυτόν τον όρο.', 404
    return items, None, 200


def generate_quiz_questions_with_status(
    query: str, count: int = 3
) -> tuple[list[dict[str, str]], str | None, int]:
    items, error, status_code = _fetch_europeana_items(query)
    if error:
        return [], error, status_code
    generated = _collect_questions(items, count)
    if not generated:
        return [], 'Τα τεκμήρια που βρέθηκαν δεν είχαν επαρκή μεταδεδομένα για δημιουργία ερωτήσεων.', 422
    return generated, None, 200


def generate_quiz_questions_from_europeana(
    query: str, count: int = 3
) -> tuple[list[dict[str, str]], str | None]:
    generated, error, _ = generate_quiz_questions_with_status(query, count=count)
    return generated, error
