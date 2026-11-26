"""Upcoming events on the public homepage are genuine, live, and site-scoped."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.models import EventPage, SectionIndexPage


class HomepageEventDiscoveryTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Current Hope website", slug="current-hope-website",
        ))
        self.home.save_revision().publish()
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.save(update_fields=["root_page"])
        self.events = self.home.add_child(instance=SectionIndexPage(
            title="Mission Events", slug="events", section_kind="events",
        ))
        self.events.save_revision().publish()
        self.foreign_home = root.add_child(instance=HomePage(
            title="Another NGO", slug="another-ngo-website",
        ))
        self.foreign_events = self.foreign_home.add_child(instance=SectionIndexPage(
            title="Another NGO events", slug="events", section_kind="events",
        ))
        self.opts = {"HTTP_HOST": self.site.hostname, "HTTP_X_FORWARDED_PROTO": "https"}
        self.now = timezone.now()

    def add_event(self, title, days, *, section=None, publish=True):
        parent = section or self.events
        event = parent.add_child(instance=EventPage(
            title=title, slug=title.lower().replace(" ", "-"),
            summary="Synthetic event, not a real public mission event.",
            start_date=self.now + timedelta(days=days),
        ))
        if publish:
            event.save_revision().publish()
        else:
            event.unpublish()
        return event

    def test_future_events_are_ordered_and_capped_at_three(self):
        self.add_event("Event four", 14)
        one = self.add_event("Event one", 1)
        two = self.add_event("Event two", 2)
        three = self.add_event("Event three", 3)
        self.add_event("Event five", 20)
        self.add_event("An expired event", -10)
        self.add_event("An unpublished event", 1, publish=False)
        context = self.home.get_context(self._request())
        self.assertEqual([e.pk for e in context["upcoming_events"]], [
            one.pk, two.pk, three.pk,
        ])
        response = self.client.get("/", **self.opts)
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("Upcoming mission events", content)
        self.assertIn("Event one", content)
        self.assertIn("Event three", content)
        self.assertNotIn("Event four", content)
        self.assertNotIn("An expired event", content)
        self.assertNotIn("An unpublished event", content)
        self.assertIn("Browse all events", content)

    def test_restricted_and_other_site_events_are_not_promoted(self):
        restricted = self.add_event("Confidential session", 1)
        PageViewRestriction.objects.create(
            page=restricted, restriction_type="login",
        )
        self.add_event("Another organisation event", 1, section=self.foreign_events)
        response = self.client.get("/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Confidential session")
        self.assertNotContains(response, "Another organisation event")
        self.assertContains(response, "No future event dates are currently published")
        self.assertContains(response, "Explore mission events")

    def test_missing_or_restricted_event_section_hides_all_event_promotions(self):
        self.add_event("Public invitation", 1)
        PageViewRestriction.objects.create(
            page=self.events, restriction_type="login",
        )
        response = self.client.get("/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Upcoming mission events")
        self.assertNotContains(response, "Public invitation")

    def _request(self):
        from django.test import RequestFactory
        request = RequestFactory().get("/", secure=True, HTTP_HOST=self.site.hostname)
        request.site = self.site
        return request
