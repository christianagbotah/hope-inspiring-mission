"""Idempotently publish the programme partnership intake page."""
from django.core.management.base import BaseCommand
from home.models import HomePage
from mission.models import PartnershipPage


class Command(BaseCommand):
    help = "Create the public partnership page only if it is not present."

    def handle(self, *args, **kwargs):
        root = HomePage.objects.first()
        if root is None:
            raise RuntimeError("Homepage is missing")
        child = root.get_children().filter(slug="partner-with-us").first()
        if child:
            if not isinstance(child.specific, PartnershipPage):
                raise RuntimeError("Existing slug is not the expected page type")
            self.stdout.write(f"Existing partnership page: id={child.pk}")
            return
        page = PartnershipPage(
            title="Partner With Us",
            slug="partner-with-us",
            summary=(
                "Work with Hope Inspiring Mission to support education, "
                "community projects and sustainable programmes."
            ),
            search_description=(
                "Corporate sponsorships, church partnerships, volunteering "
                "and community collaborations with Hope Inspiring Mission."
            ),
        )
        root.add_child(instance=page)
        page.save_revision().publish()
        self.stdout.write(f"Published partnership page: id={page.pk}")
