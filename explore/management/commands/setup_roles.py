from __future__ import annotations

from typing import Any

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from explore.roles import configure_roles


class Command(BaseCommand):
    help: str = (
        'Create/update MNEMIA Groups and Permissions '
        'and enroll existing ungrouped users as Members.'
    )

    def handle(self, *args: Any, **options: Any) -> None:
        configure_roles()
        member = Group.objects.get(name='Member')
        users = get_user_model().objects.filter(is_superuser=False, groups__isnull=True)
        count = 0
        for user in users:
            user.groups.add(member)
            count += 1
        self.stdout.write(
            self.style.SUCCESS(
                f'MNEMIA roles configured; {count} existing users assigned Member.'
            )
        )