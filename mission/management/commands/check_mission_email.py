"""Safely report mail readiness without exposing secrets or sending messages."""
import json
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from mission.mail_config import delivery_enabled


class Command(BaseCommand):
    help = "Check Hope Mission SMTP readiness. Does not reveal credentials or send email."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", help="Print a machine-readable status")
        parser.add_argument("--probe", action="store_true", help="Test opening the mail connection (no message sent)")

    def handle(self, *args, **options):
        enabled = delivery_enabled()
        report = {
            "outbound_email_enabled": enabled,
            "configured_backend": settings.EMAIL_BACKEND.rsplit(".", 2)[-2],
            "mail_host_configured": bool(settings.EMAIL_HOST and settings.EMAIL_HOST != "localhost"),
            "mail_username_provided": bool(settings.EMAIL_HOST_USER),
            "mail_password_provided": bool(settings.EMAIL_HOST_PASSWORD),
            "mail_from_configured": bool(settings.DEFAULT_FROM_EMAIL),
            "tls_enabled": bool(settings.EMAIL_USE_TLS),
            "ssl_enabled": bool(settings.EMAIL_USE_SSL),
            "smtp_port": settings.EMAIL_PORT if enabled else None,
            "probe": "not_attempted",
        }
        smtp_host_ready = (
            settings.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
            and settings.EMAIL_HOST
            and settings.EMAIL_HOST != "localhost"
        )
        if options["probe"] and smtp_host_ready:
            from django.core.mail import get_connection
            connection = get_connection(timeout=12)
            try:
                connection.open()
                report["probe"] = "connection_opened"
            except Exception as error:
                report["probe"] = "failed"
                report["probe_error_type"] = type(error).__name__
                enabled = False
            finally:
                try:
                    connection.close()
                except Exception:
                    pass
        elif options["probe"]:
            report["probe"] = "skipped_no_configured_smtp_host"
        if options["json"]:
            self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
        else:
            self.stdout.write("Mail delivery ready: " + ("YES" if enabled else "NO"))
            self.stdout.write("Backend: " + report["configured_backend"])
            self.stdout.write("SMTP host supplied: " + str(report["mail_host_configured"]))
            self.stdout.write("Transport probe: " + report["probe"])
        if not enabled:
            raise CommandError("Mail delivery is not ready; newsletter signups must remain disabled.")
