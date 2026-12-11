from __future__ import annotations

from django.contrib.auth.models import Group, User


def create_user_with_group(username: str, group_name: str) -> User:
    user = User.objects.create_user(username, password='test-password-123')
    user.groups.add(Group.objects.get(name=group_name))
    return user
