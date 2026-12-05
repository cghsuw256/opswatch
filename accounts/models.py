from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.db.models.functions import Now
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    username = models.CharField(
        _("username"), max_length=150, unique=True, db_column="account",
        help_text=_("Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only."),
        validators=[UnicodeUsernameValidator()],
        error_messages={"unique": _("A user with that username already exists.")},
    )
    password = models.CharField(_("password"), max_length=128, db_column="patched_password", default="!", db_default="!")
    legacy_password = models.CharField(max_length=200, null=True, blank=True, db_column="password")
    first_name = models.CharField(_("first name"), max_length=150, blank=True, default="", db_default="")
    last_name = models.CharField(_("last name"), max_length=150, blank=True, default="", db_default="")
    email = models.EmailField(_("email address"), blank=True, default="", db_default="")
    is_superuser = models.BooleanField(
        _("superuser status"), default=False, db_default=False,
        help_text=_("Designates that this user has all permissions without explicitly assigning them."),
    )
    is_staff = models.BooleanField(
        _("staff status"), default=False, db_default=False,
        help_text=_("Designates whether the user can log into this admin site."),
    )
    is_active = models.BooleanField(
        _("active"), default=True, db_default=True,
        help_text=_("Designates whether this user should be treated as active. Unselect this instead of deleting accounts."),
    )
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now, db_default=Now())

    class Meta(AbstractUser.Meta):
        db_table = "auth_user"
        swappable = "AUTH_USER_MODEL"

    def _get_session_auth_hash(self, secret=None):
        if getattr(settings, "PATCHED_SITE", False):
            return super()._get_session_auth_hash(secret=secret)
        return salted_hmac(
            "django.contrib.auth.models.AbstractBaseUser.get_session_auth_hash",
            self.legacy_password or "", secret=secret, algorithm="sha256",
        ).hexdigest()
