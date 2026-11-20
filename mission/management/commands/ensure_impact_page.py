"""Create the public evidence-backed Impact report page once, without sample data."""
from django.core.management.base import BaseCommand, CommandError
from home.models import HomePage
from mission.models import ImpactReportPage


class Command(BaseCommand):
    help = "Publish the public Impact report page without fabricating any programme results."

    def handle(self, *args, **options):
        home = HomePage.objects.first()
        if home is None:
            raise CommandError("Wagtail homepage is missing.")
        existing = home.get_children().filter(slug="impact").first()
        if existing:
            if not isinstance(existing.specific, ImpactReportPage):
                raise CommandError("Existing /impact/ slug belongs to a different page type.")
            self.stdout.write(f"Impact page already exists: {existing.pk}")
            return
        page = ImpactReportPage(
            title="Our Impact",
            slug="impact",
            intro=(
                "Explore documented programme outcomes, historical mission stories "
                "and the evidence we use to report responsible community impact."
            ),
            search_description=(
                "Learn how Hope Inspiring Mission documents its programmes, "
                "reports approved activities and shares stories of community support."
            ),
        )
        home.add_child(instance=page)
        page.save_revision().publish()
        self.stdout.write(f"Published new Impact page: {page.pk}")
