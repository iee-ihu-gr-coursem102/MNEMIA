from __future__ import annotations

import os
import re
from typing import Any

import requests
from django.core.cache import cache

EUROPEANA_SEARCH_URL: str = 'https://api.europeana.eu/record/v2/search.json'
EUROPEANA_RECORD_URL: str = 'https://api.europeana.eu/record/v2{record_id}.json'
METADATA_CACHE_TTL: int = 3600

EMPTY_META: dict[str, str] = {
    'image': '',
    'subject': 'Μη διαθέσιμο',
    'date': 'Μη διαθέσιμη',
    'creator': 'Άγνωστος δημιουργός',
}

PERIOD_RANGES: dict[str, str] = {
    'ancient': '[* TO 500]',
    'byzantine': '[500 TO 1453]',
    'renaissance': '[1400 TO 1600]',
    'modern': '[1601 TO 1900]',
    'contemporary': '[1901 TO *]',
}

OPEN_RIGHTS_FQ: str = (
    'RIGHTS:("http://creativecommons.org/publicdomain/mark/1.0/" OR '
    '"http://creativecommons.org/publicdomain/zero/1.0/" OR '
    '"http://creativecommons.org/licenses/by/4.0/" OR '
    '"http://creativecommons.org/licenses/by-sa/4.0/")'
)


def first_text(value: Any, default: str = '') -> str:
    if isinstance(value, list):
        return str(value[0]).strip() if value else default
    return str(value).strip() if value is not None else default


def _extract_from_dict(value: dict[str, Any]) -> str:
    for lang in ('el', 'en', 'def'):
        if lang in value:
            text = _extract_lang_value(value[lang])
            if text:
                return text
    for entry in value.values():
        text = _extract_lang_value(entry)
        if text:
            return text
    return ''


def _extract_lang_value(value: Any) -> str:
    if not value:
        return ''
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        for entry in value:
            if text := _extract_lang_value(entry):
                return text
        return ''
    if isinstance(value, dict):
        return _extract_from_dict(value)
    return ''


def _extract_image_url(obj: dict[str, Any]) -> str:
    eu_agg = obj.get('europeanaAggregation') or {}
    candidates: list[Any] = [eu_agg.get('edmPreview')]
    for agg in obj.get('aggregations', []):
        candidates.extend([agg.get('edmObject'), agg.get('edmIsShownBy')])
    for candidate in candidates:
        url = _extract_lang_value(candidate)
        if url.startswith('https://'):
            return url
    return ''


def _extract_proxy_date(proxy: dict[str, Any]) -> str:
    for field in ('year', 'dcDate', 'dctermsCreated', 'dctermsIssued'):
        if value := _extract_lang_value(proxy.get(field)):
            return value
    return ''


def _extract_proxy_fields(proxies: list[dict[str, Any]]) -> tuple[str, str, str]:
    subject, date_val, creator = '', '', ''
    for proxy in sorted(proxies, key=lambda p: bool(p.get('europeanaProxy'))):
        if not subject:
            subject = _extract_lang_value(proxy.get('dcSubject')) or _extract_lang_value(
                proxy.get('dcSubjectLangAware')
            )
        if not date_val:
            date_val = _extract_proxy_date(proxy)
        if not creator:
            creator = _extract_lang_value(proxy.get('dcCreator')) or _extract_lang_value(
                proxy.get('dcCreatorLangAware')
            )
    return subject, date_val, creator


def _extract_timespan_date(obj: dict[str, Any]) -> str:
    for timespan in obj.get('timespans', []):
        if date_val := _extract_lang_value(timespan.get('prefLabel')):
            return date_val
    return ''


def build_search_filters(selected: dict[str, str]) -> list[str]:
    fq: list[str] = []
    if selected.get('country'):
        fq.append(f'COUNTRY:"{selected["country"]}"')
    if selected.get('type'):
        fq.append(f'TYPE:"{selected["type"]}"')
    if selected.get('period'):
        fq.append(f'YEAR:{PERIOD_RANGES[selected["period"]]}')
    if selected.get('provider'):
        escaped = re.sub(r'([+\-!(){}\[\]^"~*?:\\/]|&&|\|\|)', r'\\\1', selected['provider'])
        fq.append(f'DATA_PROVIDER:"{escaped}"')
    if selected.get('rights') == 'open':
        fq.append(OPEN_RIGHTS_FQ)
    return fq


def parse_search_item(item: dict[str, Any]) -> dict[str, Any]:
    preview = item.get('edmPreview') or []
    image = first_text(preview) if preview else ''
    record_id = str(item.get('id', ''))
    return {
        'title': first_text(item.get('title'), 'Χωρίς τίτλο'),
        'record_id': record_id,
        'description': first_text(item.get('dcDescription')),
        'image': image if image.startswith('https://') else '',
        'url': f'https://www.europeana.eu/item{record_id}' if record_id.startswith('/') else '',
        'provider': first_text(item.get('dataProvider')),
        'country': first_text(item.get('country')),
    }


def _build_search_params(
    query: str, selected: dict[str, str], page: int, page_size: int
) -> dict[str, Any]:
    params: dict[str, Any] = {
        'query': query, 'rows': page_size,
        'start': (page - 1) * page_size + 1, 'profile': 'standard',
    }
    if fq := build_search_filters(selected):
        params['qf'] = fq
    return params


def _build_record_metadata(obj: dict[str, Any]) -> dict[str, str]:
    subject, date_val, creator = _extract_proxy_fields(obj.get('proxies', []))
    return {
        'image': _extract_image_url(obj),
        'subject': subject or EMPTY_META['subject'],
        'date': date_val or _extract_timespan_date(obj) or EMPTY_META['date'],
        'creator': creator or EMPTY_META['creator'],
    }


class EuropeanaClient:
    """Ενιαίος πελάτης επικοινωνίας με το Europeana REST API v2."""

    def __init__(self, api_key: str | None = None, timeout: int = 20) -> None:
        self.api_key: str | None = api_key if api_key is not None else os.getenv('EUROPEANA_API_KEY')
        self.timeout: int = timeout

    def _headers(self) -> dict[str, str]:
        return {'X-Api-Key': self.api_key or ''}

    def search_raw(self, params: dict[str, Any], timeout: int | None = None) -> dict[str, Any]:
        response = requests.get(
            EUROPEANA_SEARCH_URL,
            params=params,
            headers=self._headers(),
            timeout=timeout or self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def search_items(
        self, query: str, selected: dict[str, str], page: int, page_size: int = 12
    ) -> tuple[list[dict[str, Any]], int, str | None]:
        if not self.api_key:
            return [], 0, 'Δεν έχει οριστεί το EUROPEANA_API_KEY στο αρχείο .env.'
        try:
            data = self.search_raw(_build_search_params(query, selected, page, page_size))
            items = [parse_search_item(it) for it in data.get('items', [])]
            return items, int(data.get('totalResults') or 0), None
        except requests.Timeout:
            return [], 0, 'Η Europeana καθυστέρησε να απαντήσει. Δοκίμασε ξανά.'
        except requests.RequestException:
            return [], 0, 'Η αναζήτηση δεν ολοκληρώθηκε. Έλεγξε τα φίλτρα, τη σύνδεση και το API key.'
        except (ValueError, TypeError):
            return [], 0, 'Η υπηρεσία επέστρεψε μη έγκυρα δεδομένα.'

    def fetch_record_object(self, record_id: str) -> dict[str, Any] | None:
        if not self.api_key:
            return None
        try:
            response = requests.get(
                EUROPEANA_RECORD_URL.format(record_id=record_id),
                headers=self._headers(),
                timeout=10,
            )
            response.raise_for_status()
            return response.json().get('object', {})
        except (requests.RequestException, ValueError, TypeError):
            return None


def fetch_europeana_record_metadata(record_id: str) -> dict[str, str]:
    if not record_id or not record_id.startswith('/'):
        return dict(EMPTY_META)
    cache_key = f'mnemia_record_meta:{record_id}'
    if (cached := cache.get(cache_key)) is not None:
        return cached
    obj = EuropeanaClient().fetch_record_object(record_id)
    if obj is None:
        return dict(EMPTY_META)
    result = _build_record_metadata(obj)
    cache.set(cache_key, result, METADATA_CACHE_TTL)
    return result