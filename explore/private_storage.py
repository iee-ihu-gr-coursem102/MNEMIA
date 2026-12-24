from __future__ import annotations

import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateDocumentStorage(FileSystemStorage):
    """Αποθήκευση δικαιολογητικών εκτός MEDIA_ROOT χωρίς δημόσιο URL."""

    def __init__(self) -> None:
        super().__init__(location=None, base_url=None)

    @property
    def base_location(self) -> str:
        return str(settings.PRIVATE_DOCUMENT_ROOT)

    @property
    def location(self) -> str:
        return os.path.abspath(self.base_location)

    @property
    def base_url(self) -> str | None:
        return None

    def url(self, name: str | None) -> str:
        raise ValueError('Τα ιδιωτικά δικαιολογητικά δεν διαθέτουν δημόσιο URL.')


def private_document_storage() -> PrivateDocumentStorage:
    """Επιστρέφει δυναμικά storage instance βάσει του PRIVATE_DOCUMENT_ROOT."""
    return PrivateDocumentStorage()