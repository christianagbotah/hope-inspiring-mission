"""One explicitly authorised SMTP handoff check, never a newsletter blast.

Default invocation is read-only and never opens a network connection.
A successful submission only proves SMTP handoff, not inbox delivery,
message placement, SPF/DKIM/DMARC alignment or recipient consent.
"""
import json
import secrets
from email.utils import parseaddr

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from mission.mail_config import delivery_enabled


BACKEND = "django.core.mail.backends.smtp.EmailBackend"
LOCAL_RELAY_HOSTS = frozenset(("127.0.0.1", "::1", "[::1]"))
MISSION_DOMAIN = "hopeinspiringmission.org"


def inspect_mail_transport():
    sender = parseaddr(getattr(settings, "DEFAULT_FROM_EMAIL", ""))[1]
    recipient = (getattr(settings, "HIM_NOTIFICATION_EMAIL", "") or "").strip()
    try:
        validate_email(sender)
        valid_sender = True
    except ValidationError:
        valid_sender = False
    try:
        validate_email(recipient)
        valid_recipient = True
    except ValidationError:
        valid_recipient = False
    host = (getattr(settings, "EMAIL_HOST", "") or "").strip().lower()
    local_relay = host in LOCAL_RELAY_HOSTS
    ssl = bool(getattr(settings, "EMAIL_USE_SSL", False))
    tls = bool(getattr(settings, "EMAIL_USE_TLS", False))
    secure_transport = bool(local_relay or (host and (ssl != tls) and (ssl or tls)))
    enabled = bool(getattr(settings, "HIM_EMAIL_DELIVERY_ENABLED", False))
    smtp = getattr(settings, "EMAIL_BACKEND", "") == BACKEND
    sender_domain = sender.rsplit("@", 1)[-1].lower() if valid_sender else ""
    aligned = sender_domain == MISSION_DOMAIN or sender_domain.endswith(
        "." + MISSION_DOMAIN
    )
    return {
        "configured_smtp_backend": smtp,
        "website_email_enabled": enabled,
        "configured_recipient_valid": valid_recipient,
        "configured_sender_valid": valid_sender,
        "sender_domain_aligned": aligned,
        "local_relay": local_relay,
        "protected_submission_transport": secure_transport,
        "eligible_for_controlled_test": bool(
            smtp and enabled and valid_recipient and valid_sender
            and secure_transport and delivery_enabled()
        ),
        "inbox_verified": False,
        "dns_and_dkim_verified": False,
        "disclaimer": (
            "This test cannot verify recipient inbox receipt, spam placement, "
            "SPF/DKIM/DMARC authentication or mailbox ownership."
        ),
    }


class Command(BaseCommand):
    help = (
        "Read-only by default. Send a single explicitly approved SMTP test "
        "only to the configured Hope Mission notification inbox."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--send", action="store_true",
            help="Submit exactly one test email; never implied by default",
        )
        parser.add_argument(
            "--authorize-test", action="store_true",
            help="Explicit operator confirmation that one controlled test is approved",
        )
        parser.add_argument(
            "--confirm-recipient", default="",
            help="Must exactly match the configured notification recipient",
        )

    def handle(self, *args, **options):
        status = inspect_mail_transport()
        if not options["send"]:
            if options["authorize_test"] or options["confirm_recipient"]:
                raise CommandError("To request a send, provide --send explicitly.")
            self.stdout.write(json.dumps({
                "mode": "read_only",
                "email_sent": False,
                "smtp_accepted": False,
                **status,
            }, sort_keys=True))
            return

        if not options["authorize_test"]:
            raise CommandError(
                "No message sent: --authorize-test is required alongside --send."
            )
        target = (getattr(settings, "HIM_NOTIFICATION_EMAIL", "") or "").strip()
        if not target or options["confirm_recipient"] != target:
            raise CommandError(
                "No message sent: recipient must exactly match the configured "
                "mission notification inbox."
            )
        if not status["eligible_for_controlled_test"]:
            raise CommandError(
                "No message sent: SMTP transport, sending switch, sender, "
                "recipient or protected transport is not ready."
            )

        smoke_id = secrets.token_hex(6)
        note = (
            "One-time, operator-authorised Hope Inspiring Mission mail check.\n"
            "No visitor, donor or newsletter data was included.\n"
            f"Test reference: {smoke_id}\n\n"
            "If you personally received this message, review the destination "
            "mailbox folder and full headers, including SPF, DKIM and DMARC, "
            "before marking delivery as verified.\n"
            "SMTP submission alone is not proof of inbox delivery.\n"
        )
        try:
            message = EmailMessage(
                subject=f"Hope Mission controlled mail check [{smoke_id}]",
                body=note,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[target],
                headers={"X-Hope-Mail-Check": smoke_id},
            )
            accepted = message.send(fail_silently=False)
        except Exception:
            # Do not print SMTP exception strings: they can contain credentials,
            # addresses, infrastructure information or recipient identifiers.
            raise CommandError(
                "SMTP submission failed. Inspect private mail service logs; "
                "inbox delivery remains unverified."
            ) from None

        if accepted != 1:
            raise CommandError(
                "The mail backend did not accept the single test message. "
                "No delivery claim is permitted."
            )
        self.stdout.write(json.dumps({
            "mode": "one_authorised_test",
            "email_sent": True,
            "smtp_accepted": True,
            "message_reference": smoke_id,
            "inbox_verified": False,
            "dns_and_dkim_verified": False,
            "disclaimer": status["disclaimer"],
        }, sort_keys=True))
