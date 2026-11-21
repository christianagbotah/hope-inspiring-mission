"""Explicit, isolated SQLite settings for repeatable development tests.

Never changes production Wagtail configuration or touches its PostgreSQL data.
Use DJANGO_SETTINGS_MODULE=himsite.settings.test with manage.py test.
"""
from .base import *  # noqa: F403,F401

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
ALLOWED_HOSTS = [
    "localhost", "127.0.0.1", "testserver",
    "hope-staging.163.245.212.15.sslip.io",
    "www.hopeinspiringmission.org", "hopeinspiringmission.org",
]
CSRF_TRUSTED_ORIGINS = [
    "https://hope-staging.163.245.212.15.sslip.io",
    "https://www.hopeinspiringmission.org",
    "https://localhost",
]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
HIM_STAGING = True
HIM_EMAIL_DELIVERY_ENABLED = False
