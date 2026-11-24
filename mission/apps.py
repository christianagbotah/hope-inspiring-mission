"""Mission Django application lifecycle."""
from django.apps import AppConfig


class MissionConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "mission"
    verbose_name = "Hope Inspiring Mission"

    def ready(self):
        # Capture the repository commit before any HTTP request. This prevents
        # an old worker that first receives /healthz/ after git pull from
        # presenting the new checkout as if it had restarted.
        from . import release_info  # noqa: F401
        from . import admin_login_guard  # noqa: F401
