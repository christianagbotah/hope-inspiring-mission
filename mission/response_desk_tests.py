"""Regression coverage for the private audited response desk."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from mission.models import Enquiry, EnquiryStaffAction


class ResponseDeskTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            "response_admin", "admin@example.invalid", "StrongPassword123!"
        )
        self.other_admin = get_user_model().objects.create_superuser(
            "other_response_admin", "other@example.invalid", "StrongPassword123!"
        )
        self.staff = get_user_model().objects.create_user(
            "unprivileged_staff", "staff@example.invalid", "StrongPassword123!",
            is_staff=True,
        )
        self.today = timezone.localdate()
        self.enquiry = Enquiry.objects.create(
            kind="partnership", name="Private Sponsor",
            email="private@example.invalid", message="Confidential proposal.",
            follow_up_on=self.today,
        )
        self.path = reverse("mission_enquiry_action", args=[self.enquiry.pk])
        self.client.force_login(self.admin)

    def test_claim_and_schedule_create_distinct_private_audit_events(self):
        result = self.client.post(self.path, {"action": "claim"})
        self.assertEqual(result.status_code, 302)
        self.assertIn("#follow-up-queue", result["Location"])
        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.assigned_to_id, self.admin.pk)
        event = EnquiryStaffAction.objects.get()
        self.assertEqual(event.action, "claim")
        self.assertEqual(event.actor_id, self.admin.pk)
        self.assertNotIn("private@example.invalid", repr(event))
        self.assertNotIn("Confidential proposal.", repr(event))
        self.assertEqual(self.enquiry.stage, "new")
        # Repeated claim is idempotent and doesn't produce a duplicate event.
        self.assertEqual(self.client.post(self.path, {"action": "claim"}).status_code, 302)
        self.assertEqual(EnquiryStaffAction.objects.count(), 1)

        due = self.today + timedelta(days=3)
        response = self.client.post(self.path, {
            "action": "schedule", "follow_up_on": due.isoformat()
        })
        self.assertEqual(response.status_code, 302)
        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.follow_up_on, due)
        self.assertEqual(self.enquiry.stage, "new")
        event = EnquiryStaffAction.objects.filter(action="schedule").get()
        self.assertEqual(event.previous_follow_up_on, self.today)
        self.assertEqual(event.new_follow_up_on, due)

    def test_contact_is_never_recorded_without_explicit_attestation(self):
        due = (self.today + timedelta(days=5)).isoformat()
        response = self.client.post(self.path, {
            "action": "contacted", "follow_up_on": due
        })
        self.assertEqual(response.status_code, 400)
        self.enquiry.refresh_from_db()
        self.assertIsNone(self.enquiry.contacted_at)
        self.assertEqual(self.enquiry.stage, "new")
        self.assertFalse(EnquiryStaffAction.objects.exists())
        response = self.client.post(self.path, {
            "action": "contacted", "follow_up_on": due,
            "contact_confirm": "yes",
        })
        self.assertEqual(response.status_code, 302)
        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.stage, "contacted")
        self.assertEqual(self.enquiry.assigned_to_id, self.admin.pk)
        self.assertEqual(self.enquiry.follow_up_on.isoformat(), due)
        self.assertIsNotNone(self.enquiry.contacted_at)
        self.assertTrue(self.enquiry.read)
        self.assertEqual(EnquiryStaffAction.objects.get().action, "contacted")

    def test_invalid_dates_and_unknown_actions_are_rejected_without_changes(self):
        for date_str in ("2030-01-01", "2026-02-30", "tomorrow", "", "2021-01-01"):
            with self.subTest(date_str=date_str):
                response = self.client.post(self.path, {
                    "action": "schedule", "follow_up_on": date_str
                })
                self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.client.post(self.path, {"action": "remove"}).status_code, 400
        )
        self.assertEqual(EnquiryStaffAction.objects.count(), 0)
        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.follow_up_on, self.today)

    def test_closed_or_other_staff_assigned_leads_cannot_be_taken(self):
        self.enquiry.stage = "closed"
        self.enquiry.save(update_fields=["stage"])
        self.assertEqual(
            self.client.post(self.path, {"action": "claim"}).status_code, 409
        )
        self.enquiry.stage = "new"
        self.enquiry.assigned_to = self.other_admin
        self.enquiry.save(update_fields=["stage", "assigned_to"])
        for action in ("claim", "schedule", "contacted"):
            data = {"action": action, "follow_up_on": self.today.isoformat(),
                    "contact_confirm": "yes"}
            self.assertEqual(self.client.post(self.path, data).status_code, 409)
        self.assertFalse(EnquiryStaffAction.objects.exists())
        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.assigned_to_id, self.other_admin.pk)

    def test_login_superuser_and_post_are_required(self):
        self.assertEqual(self.client.get(self.path).status_code, 405)
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.post(self.path, {"action": "claim"}).status_code, 302
        )
        self.client.logout()
        self.assertEqual(
            self.client.post(self.path, {"action": "claim"}).status_code, 302
        )
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_csrf_token_is_required(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(
            csrf_client.post(self.path, {"action": "claim"}).status_code, 403
        )
        self.assertFalse(EnquiryStaffAction.objects.exists())
        response = csrf_client.get("/admin/growth/")
        self.assertEqual(response.status_code, 200)
        token = response.cookies["csrftoken"].value
        result = csrf_client.post(
            self.path, {"action": "claim"}, HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(result.status_code, 302)
        self.assertEqual(EnquiryStaffAction.objects.count(), 1)

    def test_action_shows_only_on_private_growth_dashboard(self):
        self.client.post(self.path, {"action": "claim"})
        response = self.client.get("/admin/growth/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Follow-up response desk")
        self.assertContains(response, "Recent staff follow-up activity")
        self.assertContains(response, "Assigned to staff member")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])
