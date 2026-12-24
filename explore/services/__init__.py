from __future__ import annotations

from .europeana import (
    EuropeanaClient,
    fetch_europeana_record_metadata,
    first_text,
)
from .quiz_generator import generate_quiz_questions_from_europeana
from .recommendations import get_recommended_exhibitions

__all__: list[str] = [
    'EuropeanaClient',
    'fetch_europeana_record_metadata',
    'first_text',
    'generate_quiz_questions_from_europeana',
    'get_recommended_exhibitions',
]