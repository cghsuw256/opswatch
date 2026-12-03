from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.utils.crypto import constant_time_compare

from operations.models import PatchedAccount


MAINT_USERNAME = "maint"
LEGACY_MAINT_PASSWORD = "maint123"
PATCHED_MAINT_PASSWORD = "maintmaint1234"


class LegacyLabBackend(ModelBackend):
    """Keep the original maintenance password in the legacy lab only."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        user_model = get_user_model()
        if username is None:
            username = kwargs.get(user_model.USERNAME_FIELD)
        if username != MAINT_USERNAME:
            return super().authenticate(request, username=username, password=password)
        if password is None or not constant_time_compare(password, LEGACY_MAINT_PASSWORD):
            return None
        try:
            user = user_model._default_manager.get_by_natural_key(username)
        except user_model.DoesNotExist:
            return None
        if self.user_can_authenticate(user) and user.has_usable_password():
            return user
        return None


class PatchedLabBackend(ModelBackend):
    """Require explicit provisioning for both login and session restoration."""

    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and PatchedAccount.objects.filter(user_id=user.pk).exists()
