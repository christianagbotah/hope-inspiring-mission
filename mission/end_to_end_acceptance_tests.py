"""Integrated NGO acceptance journeys, strictly against an isolated test DB.

No real delivery, no production leads, no invented donations, no staff
attestations outside tests. This checks several systems together rather than
only asserting that a route happens to return HTTP 200.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from unittest.mock import patch
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.models import (
    ContactPage, Enquiry, EnquiryStaffAction, PartnershipPage,
    PublicNavigationSettings, StandardPage, VolunteerPage,
)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="smtp.example.invalid",
    HIM_EMAIL_DELIVERY_ENABLED=True,
    DEFAULT_FROM_EMAIL="no-reply@example.invalid",
    HIM_NOTIFICATION_EMAIL="mission-internal@example.invalid",
)
class NonprofitEndToEndAcceptanceTests(TestCase):
    """Public -> durable records -> staff-only actions -> useful reporting."""

    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Isolated acceptance homepage", slug="isolated-acceptance",
        ))
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.hostname = "www.hopeinspiringmission.org"
        self.site.save(update_fields=["root_page", "hostname"])

        self.home.add_child(instance=ContactPage(title="Contact", slug="contact"))
        self.home.add_child(instance=VolunteerPage(title="Volunteer", slug="volunteer"))
        self.home.add_child(instance=PartnershipPage(
            title="Partner with us", slug="partner-with-us",
        ))
        self.draft = self.home.add_child(instance=StandardPage(
            title="Editorial draft proof", slug="editorial-draft-proof",
            summary="A private draft awaiting approval.",
        ))
        self.draft.live = False
        self.draft.save(update_fields=["live"])

        User = get_user_model()
        self.owner = User.objects.create_superuser(
            username="isolated-acceptance-owner",
            email="owner@example.invalid",
            password="test-only-password-irrelevant-to-production",
        )
        self.handler = User.objects.create_user(
            username="isolated-acceptance-handler",
            email="handler@example.invalid",
            password="test-only-password-irrelevant-to-production",
            is_staff=True,
        )
        self.handler.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="mission",
                codename="handle_assigned_enquiries",
            ),
            Permission.objects.get(
                content_type__app_label="wagtailadmin",
                codename="access_admin",
            ),
        )
        self.common = {
            "HTTP_HOST": self.site.hostname,
            "HTTP_X_FORWARDED_PROTO": "https",
            # A genuine HTTPS browser submits a same-origin Origin header.
            # Django's strict HTTPS CSRF middleware rejects a bare POST
            # token without either trusted Origin or Referer.
            "HTTP_ORIGIN": f"https://{self.site.hostname}",
        }
        self.visitor = Client(enforce_csrf_checks=True)
        self.owner_browser = Client(enforce_csrf_checks=True)
        self.handler_browser = Client(enforce_csrf_checks=True)
        self.owner_browser.force_login(self.owner)
        self.handler_browser.force_login(self.handler)

    def _submit_real_form(self, kind, path, index):
        landing = self.visitor.get(path, **self.common)
        self.assertEqual(landing.status_code, 200)
        self.assertIn("csrftoken", self.visitor.cookies)
        token = self.visitor.cookies["csrftoken"].value
        payload = {
            "kind": kind,
            "name": f"Isolated {kind.title()} Visitor",
            "email": f"{kind}{index}@example.invalid",
            "message": "Please contact me about the Hope Mission community programmes.",
            "subject": f"Enquiry about {kind}",
            "organization": "Example Organisation" if kind == "partnership" else "",
            "consent": "on",
            "website": "",
        }
        response = self.visitor.post(
            "/api/contact/", payload, **self.common,
            HTTP_X_CSRFTOKEN=token,
            HTTP_REFERER=f"https://{self.site.hostname}{path}",
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].endswith(path + "?sent=1"))
        lead = Enquiry.objects.get(email=payload["email"])
        self.assertEqual(lead.kind, kind)
        self.assertEqual(lead.stage, "new")
        self.assertIsNone(lead.assigned_to_id)
        self.assertIsNotNone(lead.follow_up_on)
        self.assertEqual(lead.mail_handoff_status, "accepted")
        return lead, payload

    @patch("mission.views.send_mail", return_value=1)
    def test_three_public_forms_to_private_response_and_reports(self, send_mock):
        received = [
            self._submit_real_form("contact", "/contact/", 1),
            self._submit_real_form("volunteer", "/volunteer/", 2),
            self._submit_real_form("partnership", "/partner-with-us/", 3),
        ]
        self.assertEqual(Enquiry.objects.count(), 3)
        # The configured SMTP backend is *never contacted*. Patch the
        # outgoing boundary to simulate three accepted handoffs; this is
        # not proof of an actual email reaching any inbox.
        self.assertEqual(send_mock.call_count, 3)
        for call in send_mock.call_args_list:
            kwargs = call.kwargs
            self.assertEqual(
                kwargs["recipient_list"], ["mission-internal@example.invalid"]
            )
            self.assertIn("Review it in Wagtail CMS", kwargs["message"])
            for _, visitor_data in received:
                self.assertNotIn(visitor_data["email"], kwargs["message"])
                self.assertNotIn(visitor_data["name"], kwargs["message"])

        # Growth is private. An ordinary staff handler cannot inspect
        # all enquiries before ownership is assigned.
        self.assertEqual(
            self.visitor.get("/admin/growth/", **self.common).status_code, 302
        )
        self.assertEqual(
            self.handler_browser.get("/admin/growth/", **self.common).status_code, 302
        )
        dashboard = self.owner_browser.get("/admin/growth/", **self.common)
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("no-store", dashboard["Cache-Control"])
        self.assertIn("noindex", dashboard["X-Robots-Tag"])
        self.assertEqual(dashboard.context["production_handover"]["open_enquiry_count"], 3)
        self.assertEqual(
            dashboard.context["production_handover"]["approved_giving_channel_count"], 0,
        )
        self.assertEqual(send_mock.call_count, 3)

        # Owner claims one genuine (synthetic only in test DB) record.
        first = received[0][0]
        token = self.owner_browser.cookies["csrftoken"].value
        action_url = f"/admin/growth/enquiries/{first.pk}/action/"
        claim = self.owner_browser.post(
            action_url, {"action": "claim"}, HTTP_X_CSRFTOKEN=token,
            **self.common,
        )
        self.assertEqual(claim.status_code, 302)
        first.refresh_from_db()
        self.assertEqual(first.assigned_to_id, self.owner.pk)
        self.assertEqual(EnquiryStaffAction.objects.filter(action="claim").count(), 1)

        # Merely clicking contacted without real staff attestation must fail.
        denied = self.owner_browser.post(
            action_url, {"action": "contacted"},
            HTTP_X_CSRFTOKEN=token, **self.common,
        )
        self.assertEqual(denied.status_code, 400)
        first.refresh_from_db()
        self.assertIsNone(first.contacted_at)

        # Assign another visitor to the handler, as an owner would do in CMS.
        second = received[1][0]
        second.assigned_to = self.handler
        second.save(update_fields=["assigned_to"])
        handler_queue = self.handler_browser.get("/admin/my-followups/", **self.common)
        self.assertEqual(handler_queue.status_code, 200)
        self.assertContains(handler_queue, received[1][1]["name"])
        self.assertNotContains(handler_queue, received[2][1]["name"])
        self.assertNotContains(handler_queue, received[2][1]["email"])
        handler_token = self.handler_browser.cookies["csrftoken"].value
        # Move beyond the initial two-working-day target, regardless of weekday.
        # A no-op date change correctly produces no extra audit event.
        due = second.follow_up_on + timedelta(days=7)
        scoped_action = self.handler_browser.post(
            f"/admin/my-followups/{second.pk}/action/",
            {"action": "schedule", "follow_up_on": due.isoformat()},
            HTTP_X_CSRFTOKEN=handler_token, **self.common,
        )
        self.assertEqual(scoped_action.status_code, 302)
        second.refresh_from_db()
        self.assertEqual(second.follow_up_on, due)
        self.assertEqual(second.stage, "new")
        self.assertIsNone(second.contacted_at)

        # Cross-visitor ID guessing is denied even for a staff handler.
        third = received[2][0]
        attempt = self.handler_browser.post(
            f"/admin/my-followups/{third.pk}/action/",
            {"action": "schedule", "follow_up_on": due.isoformat()},
            HTTP_X_CSRFTOKEN=handler_token, **self.common,
        )
        self.assertEqual(attempt.status_code, 404)
        self.assertEqual(EnquiryStaffAction.objects.count(), 2)

        # Management CSV reports only programme metrics, not visitor PII.
        month = timezone.localdate().strftime("%Y-%m")
        csv_response = self.owner_browser.get(
            f"/admin/growth/export.csv?month={month}", **self.common,
        )
        self.assertEqual(csv_response.status_code, 200)
        content = csv_response.content.decode()
        self.assertIn("new_enquiries", content)
        for _, visitor_data in received:
            self.assertNotIn(visitor_data["name"], content)
            self.assertNotIn(visitor_data["email"], content)
        self.assertEqual(send_mock.call_count, 3)
        from mission.models import VerifiedGift
        self.assertEqual(VerifiedGift.objects.count(), 0)

    def test_editor_can_publish_draft_without_prematurely_exposing_it(self):
        settings = PublicNavigationSettings.objects.create(site=self.site)
        settings.menu_groups = [
            ("group", {"label": "Latest News", "pages": [self.draft]})
        ]
        settings.full_clean()
        settings.save()

        before = self.visitor.get("/", **self.common)
        self.assertEqual(before.status_code, 200)
        self.assertNotIn(b"Latest News", before.content)
        self.assertNotIn(b"editorial-draft-proof", before.content)
        self.assertEqual(
            self.visitor.get("/editorial-draft-proof/", **self.common).status_code,
            404,
        )
        self.assertEqual(
            self.visitor.get("/admin/editorial/", **self.common).status_code, 302,
        )
        workspace = self.owner_browser.get("/admin/editorial/", **self.common)
        self.assertEqual(workspace.status_code, 200)
        self.assertContains(workspace, "Editorial draft proof")
        self.assertContains(
            workspace, f"/admin/pages/{self.draft.pk}/edit/"
        )
        edit = self.owner_browser.get(
            f"/admin/pages/{self.draft.pk}/edit/", **self.common,
        )
        self.assertEqual(edit.status_code, 200)

        # A real Wagtail revision/publish workflow; never publishes a
        # synthetic page on the production website.
        self.draft.summary = "An approved editorial programme update."
        self.draft.save_revision().publish()
        live = self.visitor.get("/editorial-draft-proof/", **self.common)
        self.assertEqual(live.status_code, 200)
        self.assertContains(live, "An approved editorial programme update.")
        nav = self.visitor.get("/", **self.common).content.decode()
        self.assertIn("Latest News", nav)
        self.assertIn('href="/editorial-draft-proof/"', nav)

        # The site's own Wagtail restriction remains authoritative and
        # immediately removes the page from navigation when enabled.
        PageViewRestriction.objects.create(
            page=self.draft, restriction_type="login",
        )
        nav = self.visitor.get("/", **self.common).content.decode()
        self.assertNotIn("Latest News", nav)
        self.assertNotIn('href="/editorial-draft-proof/"', nav)
