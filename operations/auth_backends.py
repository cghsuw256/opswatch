from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from operations.models import PatchedAccount


MAINT_USERNAME = "maint"
LEGACY_MAINT_PASSWORD = "maint123"
PATCHED_MAINT_PASSWORD = "maintmaint1234"


class LegacyLabBackend(ModelBackend):
    """Use isolated plaintext credentials in the legacy lab only."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        account = username if username is not None else kwargs.get("account")
        if account is None:
            account = kwargs.get(get_user_model().USERNAME_FIELD)
        if account is None or password is None:
            return None
        user_model = get_user_model()
        try:
            user = user_model._default_manager.get_by_natural_key(account)
        except user_model.DoesNotExist:
            return None
        if user.legacy_password == password and self.user_can_authenticate(user):
            return user
        return None


class PatchedLabBackend(ModelBackend):
    """Require explicit provisioning for both login and session restoration."""

    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and PatchedAccount.objects.filter(user_id=user.pk).exists()
