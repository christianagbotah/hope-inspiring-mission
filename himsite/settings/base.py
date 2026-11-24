"""Hope Inspiring Mission / Wagtail shared configuration.

Staging defaults to SQLite when PostgreSQL provisioning has not yet been
approved. Production requires a PostgreSQL URL via the private environment file.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = PROJECT_DIR.parent
load_dotenv("/home/lightworld/private/hope-wagtail/production.env", override=False)

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "temporary-local-development-key-not-for-production")
DEBUG = os.getenv("DJANGO_DEBUG", "False").lower() == "true"
ALLOWED_HOSTS = [host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if host.strip()]
CSRF_TRUSTED_ORIGINS = [host.strip() for host in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if host.strip()]

INSTALLED_APPS = [
    "home",
    "mission.apps.MissionConfig",
    "search",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.settings",
    "wagtail.contrib.sitemaps",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "modelcluster",
    "taggit",
    "django_filters",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.humanize",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.sitemaps",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "mission.admin_login_guard.AdminLoginThrottle",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
    "mission.middleware.PublicSecurityHeaders",
]

ROOT_URLCONF = "himsite.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [PROJECT_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "mission.context.site_navigation",
            ],
        },
    },
]
WSGI_APPLICATION = "himsite.wsgi.application"
if os.getenv("POSTGRES_PASSWORD"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", "hope_mission_staging"),
            "USER": os.getenv("POSTGRES_USER", "hope_app"),
            "PASSWORD": os.environ["POSTGRES_PASSWORD"],
            "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.getenv("POSTGRES_PORT", "55458"),
            "CONN_MAX_AGE": 60,
            "OPTIONS": {"connect_timeout": 5},
        }
    }
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.staging.sqlite3",
    }}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATICFILES_DIRS = [PROJECT_DIR / "static"]
STATIC_ROOT = BASE_DIR / "var/static"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "var/media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10_000
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
WAGTAIL_SITE_NAME = "Hope Inspiring Mission"

# MFA rollout is opt-in at the *deployment* level. Do not enable this just
# because the package is installed: even group-optional verification requires
# superusers to enroll an authenticator before continuing.
HIM_ADMIN_MFA_ENABLED = os.getenv("HIM_ADMIN_MFA_ENABLED", "false").lower() == "true"
HIM_ADMIN_MFA_REQUIRED = os.getenv("HIM_ADMIN_MFA_REQUIRED", "false").lower() == "true"
if HIM_ADMIN_MFA_REQUIRED and not HIM_ADMIN_MFA_ENABLED:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured(
        "HIM_ADMIN_MFA_REQUIRED cannot be true while HIM_ADMIN_MFA_ENABLED is false"
    )
if HIM_ADMIN_MFA_ENABLED:
    # The integration must precede Wagtail's admin app for template overrides.
    index = INSTALLED_APPS.index("wagtail.admin")
    INSTALLED_APPS[index:index] = [
        "wagtail_2fa",
        "django_otp",
        "django_otp.plugins.otp_totp",
    ]
    auth_index = MIDDLEWARE.index(
        "django.contrib.auth.middleware.AuthenticationMiddleware"
    )
    # Enrollment phase: integrations and device management, no enforced OTP.
    # Required phase: VerifyUserMiddleware enforces OTP for *all* Wagtail
    # staff, instead of the group-permissions variant which could leave
    # non-enrolled editors outside enforcement.
    middleware = (
        "wagtail_2fa.middleware.VerifyUserMiddleware"
        if HIM_ADMIN_MFA_REQUIRED
        else "wagtail_2fa.middleware.VerifyUserPermissionsMiddleware"
    )
    MIDDLEWARE.insert(auth_index + 1, middleware)
    WAGTAIL_2FA_REQUIRED = HIM_ADMIN_MFA_REQUIRED
    WAGTAIL_2FA_OTP_TOTP_NAME = WAGTAIL_SITE_NAME
WAGTAILADMIN_BASE_URL = os.getenv("WAGTAIL_SITE_URL", "http://127.0.0.1:3089")
WAGTAILSEARCH_BACKENDS = {"default": {"BACKEND": "wagtail.search.backends.database"}}
WAGTAILDOCS_EXTENSIONS = ["pdf", "docx", "xlsx", "txt", "csv"]
WAGTAILDOCS_MAX_UPLOAD_SIZE = 10 * 1024 * 1024
WAGTAILIMAGES_MAX_UPLOAD_SIZE = 10 * 1024 * 1024
DEFAULT_FROM_EMAIL = os.getenv("MAIL_FROM", "hopeinspiringmission@gmail.com")
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
# Sensitive SMTP settings live in the private systemd environment, never the CMS DB.
EMAIL_HOST = os.getenv("MAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("MAIL_USERNAME", "")
EMAIL_HOST_PASSWORD = os.getenv("MAIL_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "false").lower() == "true"
EMAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
EMAIL_TIMEOUT = 12
HIM_NOTIFICATION_EMAIL = os.getenv("HIM_NOTIFICATION_EMAIL", DEFAULT_FROM_EMAIL)
# Explicit readiness gate: never advertise a newsletter confirmation as sent
# until a real delivery backend has been configured and verified.
HIM_EMAIL_DELIVERY_ENABLED = os.getenv("HIM_EMAIL_DELIVERY_ENABLED", "false").lower() == "true"


SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 8 * 3600
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "False").lower() == "true"
SESSION_COOKIE_SECURE = SECURE_SSL_REDIRECT
CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT
HIM_STAGING = os.getenv("HIM_STAGING", "True").lower() == "true"
HIM_SERVE_MEDIA = os.getenv("HIM_SERVE_MEDIA", "True").lower() == "true"

LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"django.request": {"handlers": ["console"], "level": "WARNING"}},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
