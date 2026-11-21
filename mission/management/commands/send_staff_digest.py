"""Send one privacy-safe internal leads digest per calendar day, when needed.

No visitor names, addresses or message bodies leave the database in this digest.
The command is preview-only unless staff scheduling explicitly uses --send.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from mission.mail_config import delivery_enabled
from mission.models import Enquiry, StaffDigestDelivery


def digest_summary(today=None):
    if today is None:
        today = timezone.localdate()
    open_leads = Enquiry.objects.exclude(stage__in=("won", "closed"))
    due = open_leads.filter(follow_up_on__lte=today)
    new_unassigned = open_leads.filter(stage="new", assigned_to__isnull=True)
    unscheduled = open_leads.filter(follow_up_on__isnull=True)
    actionable = open_leads.filter(
        Q(follow_up_on__lte=today)
        | Q(stage="new", assigned_to__isnull=True)
        | Q(follow_up_on__isnull=True)
    )
    return {
        "actionable": actionable.count(),
        "overdue": due.filter(follow_up_on__lt=today).count(),
        "due_today": due.filter(follow_up_on=today).count(),
        "new_unassigned": new_unassigned.count(),
        "unscheduled": unscheduled.count(),
        "pending_partnerships": actionable.filter(kind="partnership").count(),
        "pending_volunteers": actionable.filter(kind="volunteer").count(),
        "pending_general": actionable.filter(kind="contact").count(),
    }


class Command(BaseCommand):
    help = (
        "Preview or send one daily internal follow-up digest (no visitor PII). "
        "Default previews only; --send delivers to the private configured recipient."
    )

    def add_arguments(self, parser):
        parser.add_argument("--send", action="store_true", help="Send the staff digest if actionable requests exist")

    def handle(self, *args, **options):
        today = timezone.localdate()
        metrics = digest_summary(today)
        self.stdout.write(
            f"STAFF_DIGEST date={today} actionable={metrics['actionable']} "
            f"overdue={metrics['overdue']} due_today={metrics['due_today']} "
            f"new_unassigned={metrics['new_unassigned']} unscheduled={metrics['unscheduled']}"
        )
        if not options["send"]:
            self.stdout.write("PREVIEW_ONLY: no email sent")
            return
        if settings.HIM_STAGING or not delivery_enabled():
            raise CommandError("Staff digest is disabled for staging or unavailable mail")
        if not metrics["actionable"]:
            self.stdout.write("NOTHING_DUE: no email sent")
            return
        address = settings.HIM_NOTIFICATION_EMAIL
        try:
            validate_email(address)
        except ValidationError as exc:
            raise CommandError("No valid internal recipient configured") from exc

        with transaction.atomic():
            StaffDigestDelivery.objects.get_or_create(digest_date=today)
            record = StaffDigestDelivery.objects.select_for_update().get(digest_date=today)
            if record.sent_at:
                self.stdout.write("ALREADY_SENT: no duplicate email")
                return
            message = (
                "Hope Inspiring Mission — internal lead response summary\n"
                f"Reporting date: {today}\n\n"
                f"Actionable enquiries: {metrics['actionable']}\n"
                f"Past due: {metrics['overdue']}\n"
                f"Due today: {metrics['due_today']}\n"
                f"New and unassigned: {metrics['new_unassigned']}\n"
                f"Unscheduled: {metrics['unscheduled']}\n\n"
                f"Partnership requests needing action: {metrics['pending_partnerships']}\n"
                f"Volunteer requests needing action: {metrics['pending_volunteers']}\n"
                f"General requests needing action: {metrics['pending_general']}\n\n"
                "Sign in and assign requests at:\n"
                "https://www.hopeinspiringmission.org/admin/growth/\n\n"
                "This message contains counts only, not visitor names, emails or messages.\n"
                "These are internal service targets, not promises to visitors.\n"
            )
            result = send_mail(
                subject="[Hope Mission] Daily lead follow-up summary",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[address],
                fail_silently=False,
            )
            if result != 1:
                raise CommandError("SMTP transport did not accept the digest")
            record.attempts += 1
            record.sent_at = timezone.now()
            record.save(update_fields=["attempts", "sent_at"])
        self.stdout.write("INTERNAL_DIGEST_SUBMITTED: 1 message to configured mission recipient")
