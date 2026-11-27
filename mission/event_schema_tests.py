"""Event JSON-LD, social preview and privacy regressions in isolated SQLite."""
from datetime import timedelta
import json
import re

from django.test import RequestFactory, TestCase
from django.utils import timezone
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.models import EventPage, SectionIndexPage
from mission.templatetags.event_schema import event_schema_for_request


class EventSchemaTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Hope local test site", slug="event-schema-home",
        ))
        self.home.save_revision().publish()
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.hostname = "www.hopeinspiringmission.org"
        self.site.save(update_fields=["root_page", "hostname"])
        self.events = self.home.add_child(instance=SectionIndexPage(
            title="Events", slug="events", section_kind="events",
        ))
        self.events.save_revision().publish()
        self.event = self.events.add_child(instance=EventPage(
            title="Upcoming community forum", slug="community-forum",
            summary="A genuine test-only community event description.",
            venue="Community centre, Accra",
            start_date=timezone.now() + timedelta(days=9),
        ))
        self.event.save_revision().publish()
        self.opts = {
            "HTTP_HOST": self.site.hostname,
            "HTTP_X_FORWARDED_PROTO": "https",
        }

    def get_page(self):
        return self.client.get(self.event.url, **self.opts)

    def event_scripts(self, response):
        html = response.content.decode()
        payloads = re.findall(
            r'<script type="application/ld\+json">([\s\S]*?)</script>', html,
        )
        return [json.loads(p) for p in payloads], html

    def test_future_public_event_has_only_grounded_event_jsonld(self):
        response = self.get_page()
        self.assertEqual(response.status_code, 200)
        payloads, html = self.event_scripts(response)
        self.assertEqual(len(payloads), 1)
        event = payloads[0]
        self.assertEqual(event["@type"], "Event")
        self.assertEqual(event["@context"], "https://schema.org")
        self.assertEqual(event["name"], self.event.title)
        self.assertEqual(event["startDate"], self.event.start_date.isoformat())
        self.assertEqual(event["url"], "https://www.hopeinspiringmission.org/events/community-forum/")
        self.assertEqual(event["location"], {
            "@type": "Place", "name": "Community centre, Accra",
        })
        self.assertEqual(event["description"], self.event.summary)
        for unverified in ("endDate", "offers", "eventStatus", "organizer",
                           "eventAttendanceMode", "performer"):
            self.assertNotIn(unverified, event)
        self.assertIn('property="og:description" content="A genuine test-only', html)
        self.assertIn('name="twitter:description" content="A genuine test-only', html)
        self.assertIn("Share this mission event", html)
        self.assertIn("Share on WhatsApp", html)
        self.assertIn("Share on LinkedIn", html)

    def test_undated_missing_venue_and_expired_event_never_emit_jsonld(self):
        for start_date, venue in (
            (None, "Community Centre"),
            (timezone.now() + timedelta(days=4), " "),
            (timezone.now() - timedelta(hours=1), "Community Centre"),
        ):
            with self.subTest(start_date=start_date, venue=venue):
                self.event.start_date = start_date
                self.event.venue = venue
                self.event.save(update_fields=["start_date", "venue"])
                response = self.get_page()
                self.assertEqual(response.status_code, 200)
                parsed, _ = self.event_scripts(response)
                self.assertEqual(parsed, [])

    def test_injected_editor_text_cannot_escape_json_script(self):
        attack = '</script><script>alert("pwn")</script>&\u2028\u2029'
        self.event.title = attack
        self.event.summary = attack
        self.event.venue = attack
        self.event.save(update_fields=["title", "summary", "venue"])
        response = self.get_page()
        self.assertEqual(response.status_code, 200)
        scripts, html = self.event_scripts(response)
        self.assertEqual(len(scripts), 1)
        self.assertEqual(scripts[0]["name"], attack)
        # Django trims trailing Unicode separator characters in venue text.
        self.assertEqual(scripts[0]["location"]["name"], attack.strip())
        self.assertIn(r"\u003C/script\u003E", html)
        self.assertIn(r"\u0026", html)
        self.assertNotIn('</script><script>alert(', html)

    def test_unpublished_restricted_and_other_site_events_have_no_schema(self):
        req = RequestFactory().get(self.event.url, secure=True, HTTP_HOST=self.site.hostname)
        req.site = self.site
        self.assertIsNotNone(event_schema_for_request(req, self.event))
        PageViewRestriction.objects.create(
            page=self.event, restriction_type="login",
        )
        self.assertIsNone(event_schema_for_request(req, self.event))
        self.event.unpublish()
        self.assertIsNone(event_schema_for_request(req, self.event))
        root = Page.get_first_root_node()
        foreign_home = root.add_child(instance=HomePage(
            title="Another nonprofit", slug="different-nonprofit",
        ))
        foreign_section = foreign_home.add_child(instance=SectionIndexPage(
            title="Their events", slug="events", section_kind="events",
        ))
        foreign = foreign_section.add_child(instance=EventPage(
            title="Other organisation's event", slug="foreign-forum",
            venue="Different place", start_date=timezone.now() + timedelta(days=2),
        ))
        foreign.save_revision().publish()
        self.assertIsNone(event_schema_for_request(req, foreign))

    def test_page_url_mismatch_never_injects_an_unrelated_event(self):
        req = RequestFactory().get("/news/", secure=True, HTTP_HOST=self.site.hostname)
        req.site = self.site
        self.assertIsNone(event_schema_for_request(req, self.event))
        self.assertEqual(self.client.get("/", **self.opts).status_code, 200)
        self.assertNotIn('"@type":"Event"', self.client.get("/", **self.opts).content.decode())
