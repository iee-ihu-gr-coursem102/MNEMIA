from __future__ import annotations

from django.conf import settings
from django.core.files.storage import FileSystemStorage


def private_document_storage() -> FileSystemStorage:
    return FileSystemStorage(location=settings.PRIVATE_DOCUMENT_ROOT, base_url=None)