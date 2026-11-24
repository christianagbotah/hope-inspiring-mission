"""Staff can only act on cases directly assigned to them."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from mission.models import Enquiry, EnquiryStaffAction


class ScopedStaffFollowupTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.handler = User.objects.create_user(
            "mission_handler", password="NotAPublicPassword#876", is_staff=True
        )
        self.other = User.objects.create_user(
            "other_handler", password="NotAPublicPassword#877", is_staff=True
        )
        self.non_handler = User.objects.create_user(
            "editor_without_leads", password="NotAPublicPassword#878", is_staff=True
        )
        permission = Permission.objects.get(
            content_type__app_label="mission", codename="handle_assigned_enquiries"
        )
        wagtail_permission = Permission.objects.get(
            content_type__app_label="wagtailadmin", codename="access_admin"
        )
        for user in (self.handler, self.other):
            user.user_permissions.add(permission, wagtail_permission)
        self.non_handler.user_permissions.add(wagtail_permission)
        self.today = timezone.localdate()
        self.owned = Enquiry.objects.create(
            kind="contact", name="Owned Request", email="owned@example.invalid",
            message="Private request for assigned handler.",
            assigned_to=self.handler, follow_up_on=self.today,
        )
        self.other_case = Enquiry.objects.create(
            kind="partnership", name="Not For This Staff",
            email="otherprivate@example.invalid",
            message="Other person's confidential request.",
            assigned_to=self.other, follow_up_on=self.today,
        )
        self.unassigned = Enquiry.objects.create(
            kind="volunteer", name="Unassigned Private",
            email="unassigned@example.invalid",
            message="No person has been assigned.",
        )
        self.url = reverse("mission_my_followups")
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.handler)

    def _csrf(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", self.client.cookies)
        return self.client.cookies["csrftoken"].value

    def action_url(self, lead):
        return reverse("mission_my_followup_action", kwargs={"enquiry_id": lead.pk})

    def test_only_assigned_open_cases_are_visible_not_others_or_financials(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Owned Request")
        self.assertNotContains(response, "Not For This Staff")
        self.assertNotContains(response, "otherprivate@example.invalid")
        self.assertNotContains(response, "unassigned@example.invalid")
        self.assertNotContains(response, "Donation reconciliation")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertEqual(response.context["total_open"], 1)

    def test_users_without_explicit_lead_permission_or_login_are_denied(self):
        self.client.force_login(self.non_handler)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 302)
        self.assertNotIn(b"Owned Request", r.content)
        self.client.logout()
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 302)
        self.assertNotIn(b"Owned Request", r.content)

    def test_permitted_staff_can_schedule_only_owned_case_with_audit(self):
        token = self._csrf()
        next_date = self.today + timedelta(days=4)
        response = self.client.post(
            self.action_url(self.owned),
            {"action": "schedule", "follow_up_on": next_date.isoformat()},
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 302)
        self.owned.refresh_from_db()
        self.assertEqual(self.owned.follow_up_on, next_date)
        self.assertIsNone(self.owned.contacted_at)
        event = EnquiryStaffAction.objects.get()
        self.assertEqual(event.enquiry_id, self.owned.pk)
        self.assertEqual(event.actor_id, self.handler.pk)
        self.assertEqual(event.action, "schedule")

    def test_attested_contact_requires_checkbox_and_creates_audit(self):
        token = self._csrf()
        data = {"action": "contacted", "follow_up_on": self.today.isoformat()}
        declined = self.client.post(
            self.action_url(self.owned), data, HTTP_X_CSRFTOKEN=token
        )
        self.assertEqual(declined.status_code, 400)
        self.assertFalse(EnquiryStaffAction.objects.exists())
        done = self.client.post(
            self.action_url(self.owned),
            dict(data, contact_confirm="yes"),
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(done.status_code, 302)
        self.owned.refresh_from_db()
        self.assertEqual(self.owned.stage, "contacted")
        self.assertTrue(self.owned.read)
        self.assertIsNotNone(self.owned.contacted_at)
        self.assertEqual(
            EnquiryStaffAction.objects.get().action, "contacted"
        )

    def test_id_guessing_does_not_update_someone_elses_or_unassigned_case(self):
        token = self._csrf()
        for lead in (self.other_case, self.unassigned):
            with self.subTest(pk=lead.pk):
                response = self.client.post(
                    self.action_url(lead),
                    {"action": "contacted",
                     "contact_confirm": "yes",
                     "follow_up_on": self.today.isoformat()},
                    HTTP_X_CSRFTOKEN=token,
                )
                self.assertEqual(response.status_code, 404)
        self.other_case.refresh_from_db()
        self.unassigned.refresh_from_db()
        self.assertEqual(self.other_case.stage, "new")
        self.assertEqual(self.unassigned.stage, "new")
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_closed_case_and_unsupported_actions_are_rejected(self):
        token = self._csrf()
        self.owned.stage = "closed"
        self.owned.save(update_fields=["stage"])
        response = self.client.post(
            self.action_url(self.owned),
            {"action": "contacted", "contact_confirm": "yes",
             "follow_up_on": self.today.isoformat()},
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 404)
        self.owned.stage = "new"
        self.owned.save(update_fields=["stage"])
        r = self.client.post(
            self.action_url(self.owned),
            {"action": "claim", "follow_up_on": self.today.isoformat()},
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(r.status_code, 400)
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_csrf_and_invalid_followup_dates_are_rejected(self):
        unsafe = self.client.post(
            self.action_url(self.owned),
            {"action": "schedule", "follow_up_on": self.today.isoformat()},
        )
        self.assertEqual(unsafe.status_code, 403)
        token = self._csrf()
        for value in ("tomorrow", "2024-01-01",
                      (self.today + timedelta(days=181)).isoformat()):
            with self.subTest(value=value):
                resp = self.client.post(
                    self.action_url(self.owned),
                    {"action": "schedule", "follow_up_on": value},
                    HTTP_X_CSRFTOKEN=token,
                )
                self.assertEqual(resp.status_code, 400)
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_rendered_admin_form_has_180_day_input_bound(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'type="date"')
        self.assertContains(
            response, 'max="' + (self.today + timedelta(days=180)).isoformat() + '"',
        )
        self.assertNotContains(response, self.other_case.message)
