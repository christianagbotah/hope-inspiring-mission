"""The optional controlled SMTP smoke never sends without explicit approval."""
import io
import json
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from mission.management.commands.smoke_mission_mail import inspect_mail_transport


MAIL = {
    "DEFAULT_FROM_EMAIL": "Hope Mission <notifications@hopeinspiringmission.org>",
    "HIM_NOTIFICATION_EMAIL": "office@hopeinspiringmission.org",
    "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "EMAIL_HOST": "mail.example.org",
    "EMAIL_PORT": 587,
    "EMAIL_USE_TLS": True,
    "EMAIL_USE_SSL": False,
    "HIM_EMAIL_DELIVERY_ENABLED": True,
}


@override_settings(**MAIL)
class ControlledMailSmokeTests(SimpleTestCase):
    def test_default_is_read_only_even_when_smtp_is_ready(self):
        output = io.StringIO()
        with patch("mission.management.commands.smoke_mission_mail.EmailMessage") as mail:
            call_command("smoke_mission_mail", stdout=output)
            mail.assert_not_called()
        report = json.loads(output.getvalue())
        self.assertTrue(report["eligible_for_controlled_test"])
        self.assertFalse(report["smtp_accepted"])
        self.assertFalse(report["email_sent"])
        self.assertFalse(report["inbox_verified"])
        self.assertEqual(report["mode"], "read_only")
        self.assertNotIn(MAIL["HIM_NOTIFICATION_EMAIL"], output.getvalue())

    def test_send_requires_double_operator_intent_and_exact_target(self):
        bad = (
            {"send": True},
            {"send": True, "authorize_test": True},
            {"send": True, "authorize_test": True,
             "confirm_recipient": "attacker@example.org"},
            {"send": False, "authorize_test": True,
             "confirm_recipient": MAIL["HIM_NOTIFICATION_EMAIL"]},
        )
        for options in bad:
            with self.subTest(options=options):
                with patch("mission.management.commands.smoke_mission_mail.EmailMessage") as mail:
                    with self.assertRaises(CommandError):
                        call_command("smoke_mission_mail", **options)
                    mail.assert_not_called()

    @override_settings(EMAIL_USE_TLS=False)
    def test_plaintext_external_submission_is_refused(self):
        with patch("mission.management.commands.smoke_mission_mail.EmailMessage") as mail:
            with self.assertRaises(CommandError):
                call_command(
                    "smoke_mission_mail", send=True, authorize_test=True,
                    confirm_recipient=MAIL["HIM_NOTIFICATION_EMAIL"],
                )
            mail.assert_not_called()

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend")
    def test_console_backend_never_masquerades_as_deliverable(self):
        self.assertFalse(inspect_mail_transport()["eligible_for_controlled_test"])

    @override_settings(HIM_EMAIL_DELIVERY_ENABLED=False)
    def test_delivery_off_setting_prevents_send(self):
        self.assertFalse(inspect_mail_transport()["eligible_for_controlled_test"])

    def test_single_approved_send_only_to_preconfigured_inbox(self):
        output = io.StringIO()
        with patch("mission.management.commands.smoke_mission_mail.EmailMessage") as constructor:
            constructor.return_value.send.return_value = 1
            call_command(
                "smoke_mission_mail", send=True, authorize_test=True,
                confirm_recipient=MAIL["HIM_NOTIFICATION_EMAIL"],
                stdout=output,
            )
            self.assertEqual(constructor.call_count, 1)
            self.assertEqual(constructor.return_value.send.call_count, 1)
            self.assertEqual(
                constructor.call_args.kwargs["to"],
                [MAIL["HIM_NOTIFICATION_EMAIL"]],
            )
            self.assertEqual(constructor.call_args.kwargs["headers"].keys(),
                             {"X-Hope-Mail-Check"})
        report = json.loads(output.getvalue())
        self.assertTrue(report["smtp_accepted"])
        self.assertTrue(report["email_sent"])
        self.assertFalse(report["inbox_verified"])
        self.assertFalse(report["dns_and_dkim_verified"])
        self.assertRegex(report["message_reference"], r"^[0-9a-f]{12}$")
        self.assertNotIn(MAIL["HIM_NOTIFICATION_EMAIL"], output.getvalue())
        self.assertNotIn("password", output.getvalue().lower())

    def test_failed_smtp_does_not_print_address_or_exception(self):
        with patch("mission.management.commands.smoke_mission_mail.EmailMessage") as constructor:
            constructor.return_value.send.side_effect = RuntimeError(
                "secret=password office@hopeinspiringmission.org"
            )
            with self.assertRaises(CommandError) as raised:
                call_command(
                    "smoke_mission_mail", send=True, authorize_test=True,
                    confirm_recipient=MAIL["HIM_NOTIFICATION_EMAIL"],
                )
        self.assertNotIn("secret=password", str(raised.exception))
        self.assertNotIn(MAIL["HIM_NOTIFICATION_EMAIL"], str(raised.exception))
        self.assertIn("unverified", str(raised.exception))

    def test_zero_acceptances_cannot_claim_success(self):
        with patch("mission.management.commands.smoke_mission_mail.EmailMessage") as constructor:
            constructor.return_value.send.return_value = 0
            with self.assertRaises(CommandError):
                call_command(
                    "smoke_mission_mail", send=True, authorize_test=True,
                    confirm_recipient=MAIL["HIM_NOTIFICATION_EMAIL"],
                )

    @override_settings(EMAIL_HOST="127.0.0.1", EMAIL_USE_TLS=False)
    def test_local_loopback_relay_is_eligible_without_external_tls(self):
        report = inspect_mail_transport()
        self.assertTrue(report["local_relay"])
        self.assertTrue(report["protected_submission_transport"])
        self.assertTrue(report["eligible_for_controlled_test"])
