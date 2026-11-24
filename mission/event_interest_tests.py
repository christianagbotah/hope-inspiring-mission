"""Real visitor event interest -> site-scoped, consented enquiry journey.

No production data, external registration, or outgoing email is used in tests.
"""
from django.test import Client, TestCase, override_settings
from wagtail.models import Page, Site

from home.models import HomePage
from mission.models import (
    ContactPage, Enquiry, EventPage, SectionIndexPage,
)


@override_settings(HIM_EMAIL_DELIVERY_ENABLED=False)
class EventInterestJourneyTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.opts = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
        }
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Mission Home", slug="mission-home",
        ))
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.save(update_fields=["root_page"])
        self.contact = self.home.add_child(instance=ContactPage(
            title="Contact", slug="contact",
        ))
        self.section = self.home.add_child(instance=SectionIndexPage(
            title="Events", slug="events", section_kind="events",
        ))
        self.event = self.section.add_child(instance=EventPage(
            title="Community Hope Forum", slug="community-hope-forum",
            summary="Learn about the upcoming community mission activities.",
        ))

    def test_event_without_registration_link_invites_questions_not_donations(self):
        response = self.client.get(self.event.get_url(), **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, (
            f'/contact/?event={self.event.pk}#enquiry-contact'
        ))
        self.assertContains(response, "Ask about this event")
        self.assertContains(response, "Share on WhatsApp")
        self.assertNotContains(response, 'href="/donate/">Support the mission')
        self.assertNotContains(response, "External event registration")

    def test_published_event_prefills_question_without_claiming_registration(self):
        response = self.client.get(
            f"/contact/?event={self.event.pk}", **self.opts
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Event enquiry: Community Hope Forum")
        self.assertContains(
            response, 'value="Question about event: Community Hope Forum"'
        )
        self.assertContains(response, 'value="event-community-hope-forum"')
        self.assertContains(response, 'name="referral_source" value="other"')
        self.assertContains(response, "Sending a question does not register you")
        self.assertEqual(response.context["selected_event"].pk, self.event.pk)

    def test_event_context_overrides_tampered_marketing_get_tags(self):
        response = self.client.get(
            f"/contact/?event={self.event.pk}&campaign=unexpected-tag&src=whatsapp",
            **self.opts
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="event-community-hope-forum"')
        self.assertNotContains(response, 'value="unexpected-tag"')
        self.assertContains(response, 'name="referral_source" value="other"')

    def test_consent_form_creates_real_tracked_question_not_registration(self):
        browser = Client(enforce_csrf_checks=True)
        page = browser.get(f"/contact/?event={self.event.pk}", **self.opts)
        self.assertEqual(page.status_code, 200)
        csrf = browser.cookies["csrftoken"].value
        subject = "Question about event: Community Hope Forum"
        data = {
            "kind": "contact",
            "name": "Visitor Interest Test",
            "email": "attendee@example.invalid",
            "subject": subject,
            "message": "Please tell me more about the activities at this event.",
            "referral_source": "other",
            "outreach_campaign": "event-community-hope-forum",
            "consent": "on",
            "website": "",
        }
        result = browser.post(
            "/api/contact/", data, HTTP_X_CSRFTOKEN=csrf,
            HTTP_ORIGIN="https://" + self.host,
            HTTP_REFERER=f"https://{self.host}/contact/?event={self.event.pk}",
            **self.opts,
        )
        self.assertEqual(result.status_code, 302)
        self.assertEqual(Enquiry.objects.count(), 1)
        lead = Enquiry.objects.get()
        self.assertEqual(lead.kind, "contact")
        self.assertEqual(lead.subject, subject)
        self.assertEqual(lead.referral_source, "other")
        self.assertEqual(lead.outreach_campaign, "event-community-hope-forum")
        self.assertIsNone(lead.interested_campaign_id)
        self.assertEqual(lead.mail_handoff_status, "disabled")

    def test_other_site_or_unpublished_event_cannot_prefill_context(self):
        root = Page.get_first_root_node()
        foreign_home = root.add_child(instance=HomePage(
            title="Another Organisation", slug="another-organisation",
        ))
        foreign_section = foreign_home.add_child(instance=SectionIndexPage(
            title="Events elsewhere", slug="events-elsewhere",
            section_kind="events",
        ))
        foreign = foreign_section.add_child(instance=EventPage(
            title="Confidential unrelated event", slug="foreign-event",
        ))
        draft = self.section.add_child(instance=EventPage(
            title="Unpublished planning event", slug="planning-only",
        ))
        draft.live = False
        draft.save(update_fields=["live"])
        for eid in [foreign.pk, draft.pk]:
            with self.subTest(event=eid):
                response = self.client.get(f"/contact/?event={eid}", **self.opts)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("selected_event", response.context)
                self.assertNotContains(response, "event-foreign-event")
                self.assertNotContains(response, "Unpublished planning event")
        self.assertNotContains(
            self.client.get("/contact/", **self.opts),
            "Question about event:",
        )

    def test_invalid_query_never_reflects_event_id_or_private_title(self):
        for query in ("0", "-1", "abc", "9" * 100, "<script>alert(1)</script>"):
            with self.subTest(query=query):
                response = self.client.get(
                    "/contact/", {"event": query}, **self.opts
                )
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("selected_event", response.context)
                self.assertNotContains(response, "Question about event:")
                self.assertNotContains(response, "<script>alert(1)</script>")

    def test_external_registration_does_not_remove_questions_option(self):
        self.event.registration_url = "https://events.example.invalid/signup"
        self.event.save(update_fields=["registration_url"])
        response = self.client.get(self.event.get_url(), **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "External event registration")
        self.assertContains(response, "Ask about this event")
