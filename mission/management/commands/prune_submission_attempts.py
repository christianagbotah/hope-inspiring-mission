"""Prune short-lived hashed anti-spam attempt records; never deletes enquiries."""
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from mission.models import SubmissionAttempt


class Command(BaseCommand):
    help = "Delete only hashed form rate-limit attempts older than the retention window."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=2)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        days = options["days"]
        if days < 2 or days > 30:
            raise ValueError("Retention window must be between 2 and 30 days.")
        cutoff = timezone.now() - timedelta(days=days)
        qs = SubmissionAttempt.objects.filter(created_at__lt=cutoff)
        count = qs.count()
        if not options["dry_run"]:
            qs.delete()
        self.stdout.write(
            ("Would prune " if options["dry_run"] else "Pruned ")
            + str(count) + " expired hashed attempt records."
        )
