from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from explore.roles import ensure_roles_and_permissions


class Command(BaseCommand):
    help = 'Δημιουργεί ή ενημερώνει τους ρόλους (Groups) και τα δικαιώματα του MNEMIA.'

    def handle(self, *args: Any, **options: Any) -> None:
        summary = ensure_roles_and_permissions()
        for role_name, perm_count in summary.items():
            msg = f'Ρόλος "{role_name}": συγχρονίστηκε ({perm_count} δικαιώματα).'
            self.stdout.write(self.style.SUCCESS(msg))