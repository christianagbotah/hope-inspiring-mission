"""Read-only, aggregate-only readiness audit for the staged Wagtail MFA rollout.

Never generates TOTP secrets, reveals email/username/backup codes, enables
enforcement, changes roles, enrols accounts or contacts the public website.
"""
import json
from importlib.util import find_spec

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import DatabaseError


class Command(BaseCommand):
    help = "Read-only MFA configuration and aggregate owner-enrollment audit."

    def add_arguments(self, parser):
        parser.add_argument(
            "--json", action="store_true",
            help="Print safe machine-readable status without any identity details.",
        )

    def handle(self, *args, **options):
        enabled = bool(getattr(settings, "HIM_ADMIN_MFA_ENABLED", False))
        required = bool(getattr(settings, "HIM_ADMIN_MFA_REQUIRED", False))
        result = {
            "mfa_integration_enabled": enabled,
            "all_wagtail_editors_required": enabled and required,
            "package_installed": find_spec("wagtail_2fa") is not None,
            "totp_app_loaded": apps.is_installed("django_otp.plugins.otp_totp"),
            "owner_enrollment_verified": False,
            "enrolled_active_superusers": 0,
            "active_superusers": None,
            "enrolled_active_staff": 0,
            "active_staff": None,
            "audit_read_only": True,
        }
        if enabled:
            # Aggregate counts only. No usernames, OTP device keys, codes,
            # recovery details or private environment settings are printed.
            User = get_user_model()
            try:
                result["active_superusers"] = User.objects.filter(
                    is_active=True, is_superuser=True
                ).count()
                result["active_staff"] = User.objects.filter(
                    is_active=True, is_staff=True
                ).count()
                TOTPDevice = apps.get_model("otp_totp", "TOTPDevice")
                enrolled = TOTPDevice.objects.filter(
                    confirmed=True, user__is_active=True
                )
                result["enrolled_active_superusers"] = enrolled.filter(
                    user__is_superuser=True
                ).values("user_id").distinct().count()
                result["enrolled_active_staff"] = enrolled.filter(
                    user__is_staff=True
                ).values("user_id").distinct().count()
                result["owner_enrollment_verified"] = (
                    result["enrolled_active_superusers"] > 0
                )
                result["status"] = (
                    "owner_enrollment_pending"
                    if not result["owner_enrollment_verified"]
                    else "owner_enrolled_test_recovery_before_required"
                    if not required else "required_verify_real_staff_access"
                )
            except (DatabaseError, LookupError):
                result["status"] = "mfa_database_migration_pending"
        else:
            result["status"] = "disabled_pending_owner_controlled_activation"

        output = json.dumps(result, sort_keys=True)
        if options["json"]:
            self.stdout.write(output)
        else:
            self.stdout.write(
                "Hope Wagtail administrator MFA readiness (aggregate-only):"
            )
            self.stdout.write(output)
