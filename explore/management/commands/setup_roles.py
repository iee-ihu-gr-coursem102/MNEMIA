from __future__ import annotations

from django.core.management.base import BaseCommand

from explore.roles import ROLE_NAMES, configure_roles


class Command(BaseCommand):
    help = 'Δημιουργεί και συγχρονίζει τους ρόλους (Groups) και τα δικαιώματα του MNEMIA.'

    def handle(self, *args, **options) -> None:
        configure_roles()
        self.stdout.write(
            self.style.SUCCESS(
                f"Επιτυχής αρχικοποίηση ρόλων: {', '.join(ROLE_NAMES)}."
            )
        )