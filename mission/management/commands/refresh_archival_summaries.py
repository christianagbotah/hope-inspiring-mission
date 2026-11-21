"""One-off, guarded refresh of imported historical page summaries.

Only applies if title, existing summary/description, and latest draft
match the imported source text. Avoids publishing unrelated staff edits.
Preview without --apply. This never changes donation approvals or dates.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from wagtail.models import Page, Site


UPDATES = {
    22: (
        "Hope for a Better Future",
        "Invest in opportunity and community support.",
        "Explore Hope Inspiring Mission's Hope for a Better Future initiative and its focus on compassionate community support and opportunity.",
        "Learn about the Hope for a Better Future cause, its community-support purpose and opportunities to discuss partnership before campaign funding is approved.",
    ),
    33: (
        "Meet the Educators",
        "The people who make learning possible.",
        "Read this archived Hope Inspiring Mission feature recognising educators and their contributions to learning in the communities served by the organisation.",
        "Meet educators celebrated in an archived Hope Inspiring Mission feature about the importance of learning and community education.",
    ),
    34: (
        "Computer Presentation",
        "Supporting education with computer equipment.",
        "This archived Hope Inspiring Mission update documents a computer presentation supporting access to educational equipment and digital learning resources.",
        "Read the archived account of a computer presentation associated with Hope Inspiring Mission's support for digital learning and school resources.",
    ),
    35: (
        "Sponsoring SHS Student",
        "Helping learners continue their education.",
        "Read an archived Hope Inspiring Mission story about support for a senior high school student and the mission's focus on education and opportunity.",
        "Explore an archived story about Hope Inspiring Mission's support for a senior high school student and continued learning opportunities.",
    ),
    32: (
        "MOJ Classes",
        "Men of Joshua classes in Ghana, held in 2021.",
        "An archived Men of Joshua programme listing announced discipleship classes in Tema, Adenta and Akatsi, Ghana, for 7 May 2021.",
        "Explore the historical Men of Joshua discipleship classes listing for Tema, Adenta and Akatsi, Ghana, originally scheduled for 7 May 2021.",
    ),
}


class Command(BaseCommand):
    help = "Preview or safely publish source-grounded edits to five imported historical pages."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Publish the guarded changes")

    def handle(self, *args, **options):
        site = Site.objects.get(hostname="www.hopeinspiringmission.org")
        root = site.root_page
        planned = []
        with transaction.atomic():
            for page_id, (title, old, new, description) in UPDATES.items():
                page = Page.objects.get(pk=page_id).specific
                if not page.live or not page.path.startswith(root.path) or page.title != title:
                    raise CommandError(f"Page {page_id} has moved, changed title, or is not live")
                if page.summary == new and page.search_description == description:
                    self.stdout.write(f"Already updated: {page_id} {title}")
                    continue
                if page.summary != old or page.search_description != old:
                    raise CommandError(f"Source copy changed for page {page_id}; human review needed")
                draft = page.latest_revision.as_object() if page.latest_revision else None
                if draft and (
                    draft.title != page.title
                    or draft.summary != page.summary
                    or draft.search_description != page.search_description
                    or draft.slug != page.slug
                    or list(draft.body.raw_data) != list(page.body.raw_data)
                ):
                    raise CommandError(
                        f"Existing unpublished edits on page {page_id}; refusing to overwrite"
                    )
                planned.append((page, new, description))
            if not options["apply"]:
                for page, _, _ in planned:
                    self.stdout.write(f"Would update: {page.pk} {page.title}")
                self.stdout.write(f"DRY RUN: {len(planned)} editorial updates; no changes saved.")
                return
            for page, summary, description in planned:
                page.summary = summary
                page.search_description = description
                page.save_revision().publish()
                self.stdout.write(f"Published: {page.pk} {page.title}")
            self.stdout.write(self.style.SUCCESS(f"Applied {len(planned)} updates."))
