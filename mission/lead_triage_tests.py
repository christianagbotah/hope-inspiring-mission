"""Privacy, filters, pagination and audited actions of the owner-only inbox."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from mission.models import Enquiry, EnquiryStaffAction


class OwnerTriageTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_superuser(
            username="triage-owner", email="owner@example.invalid", password="test-only-pass",
        )
        self.other = User.objects.create_user(
            username="triage-staff", is_staff=True, password="test-only-pass",
        )
        self.today = timezone.localdate()
        self.past = Enquiry.objects.create(
            kind="partnership", name="PRIVATE PAST CONTACT",
            email="past@example.invalid", message="Private contact details",
            follow_up_on=self.today - timedelta(days=2),
        )
        self.today_lead = Enquiry.objects.create(
            kind="volunteer", name="PRIVATE TODAY CONTACT",
            email="today@example.invalid", message="Private volunteer message",
            follow_up_on=self.today,
        )
        self.future = Enquiry.objects.create(
            kind="contact", name="PRIVATE FUTURE CONTACT",
            email="future@example.invalid", message="Private future message",
            follow_up_on=self.today + timedelta(days=5), assigned_to=self.other,
        )
        self.unscheduled = Enquiry.objects.create(
            kind="contact", name="PRIVATE UNSCHEDULED CONTACT",
            email="unscheduled@example.invalid", message="Private unscheduled message",
        )
        self.closed = Enquiry.objects.create(
            kind="partnership", name="CLOSED PRIVATE PERSON",
            email="closed@example.invalid", message="Private closed message",
            stage="closed", follow_up_on=self.today - timedelta(days=5),
        )
        self.url = reverse("mission_lead_triage")

    def test_only_owner_can_read_private_leads(self):
        guest = self.client.get(self.url)
        self.assertEqual(guest.status_code, 302)
        self.assertNotIn(b"PRIVATE PAST CONTACT", guest.content)
        self.client.force_login(self.other)
        denied = self.client.get(self.url)
        self.assertEqual(denied.status_code, 302)
        self.assertNotIn(b"PRIVATE TODAY CONTACT", denied.content)
        self.client.force_login(self.owner)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("private", response["Cache-Control"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertEqual(response["Referrer-Policy"], "same-origin")
        self.assertContains(response, "PRIVATE PAST CONTACT")
        self.assertNotContains(response, "PRIVATE FUTURE CONTACT")
        self.assertNotContains(response, "CLOSED PRIVATE PERSON")
        self.assertEqual(response.context["counts"], {
            "all": 4, "unassigned": 3, "overdue": 1, "today": 1,
            "upcoming": 1, "unscheduled": 1,
        })

    def test_filter_categories_and_invalid_filter(self):
        self.client.force_login(self.owner)
        expected = {
            "unassigned": {self.past.pk, self.today_lead.pk, self.unscheduled.pk},
            "overdue": {self.past.pk},
            "today": {self.today_lead.pk},
            "upcoming": {self.future.pk},
            "unscheduled": {self.unscheduled.pk},
            "all": {self.past.pk, self.today_lead.pk, self.future.pk, self.unscheduled.pk},
        }
        for name, ids in expected.items():
            with self.subTest(category=name):
                response = self.client.get(self.url, {"filter": name})
                self.assertEqual({p.pk for p in response.context["rows"]}, ids)
                self.assertNotContains(response, "CLOSED PRIVATE PERSON")
        response = self.client.get(self.url, {"filter": "<script>alert(1)</script>"})
        self.assertEqual(response.context["active_filter"], "unassigned")
        self.assertNotContains(response, "<script>alert(1)</script>")

    @patch("mission.views.send_mail")
    def test_claim_from_triage_is_audited_and_does_not_send_mail(self, mail):
        self.client.force_login(self.owner)
        url = reverse("mission_enquiry_action", args=[self.past.pk])
        response = self.client.get(self.url)
        self.assertContains(response, 'name="return_to" value="triage"')
        result = self.client.post(url, {"action": "claim", "return_to": "triage"})
        self.assertRedirects(result, self.url + "?filter=unassigned", fetch_redirect_response=False)
        self.past.refresh_from_db()
        self.assertEqual(self.past.assigned_to_id, self.owner.pk)
        self.assertEqual(self.past.stage, "new")
        self.assertEqual(EnquiryStaffAction.objects.get().action, "claim")
        mail.assert_not_called()
        self.assertNotIn(self.past.pk, [p.pk for p in self.client.get(self.url).context["rows"]])

    def test_action_redirect_is_whitelisted_not_an_open_redirect(self):
        self.client.force_login(self.owner)
        url = reverse("mission_enquiry_action", args=[self.past.pk])
        result = self.client.post(url, {"action": "claim", "return_to": "https://evil.example.invalid/"})
        self.assertEqual(result.status_code, 302)
        self.assertEqual(result["Location"], reverse("mission_growth_dashboard") + "#follow-up-queue")
        no_action = self.client.post(self.url, {"action": "claim"})
        self.assertEqual(no_action.status_code, 405)

    def test_pagination_preserves_whitelisted_filter_and_hides_closed(self):
        for i in range(30):
            Enquiry.objects.create(
                kind="contact", name=f"Private Page Person {i}",
                email=f"bulk{i}@example.invalid", message="Private page test message",
                follow_up_on=self.today + timedelta(days=i % 4),
            )
        self.client.force_login(self.owner)
        first = self.client.get(self.url, {"filter": "unassigned", "page": 1})
        self.assertEqual(len(first.context["rows"]), 25)
        self.assertContains(first, "?filter=unassigned&amp;page=2")
        second = self.client.get(self.url, {"filter": "unassigned", "page": 2})
        self.assertEqual(len(second.context["rows"]), 8)
        first_ids = {p.pk for p in first.context["rows"]}
        second_ids = {p.pk for p in second.context["rows"]}
        self.assertFalse(first_ids & second_ids)
        self.assertNotIn(self.closed.pk, first_ids | second_ids)

    def test_action_forms_keep_the_effective_filter_and_page(self):
        # Enough overdue items to reach a second page without relying on
        # real visitors, the current weekday, or mutable production records.
        for i in range(29):
            Enquiry.objects.create(
                kind="contact", name=f"Overdue synthetic lead {i}",
                email=f"overdue-qa-{i}@example.invalid", message="Test only",
                follow_up_on=self.today - timedelta(days=1),
            )
        self.client.force_login(self.owner)
        second = self.client.get(self.url, {"filter": "overdue", "page": "2"})
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.context["page_obj"].number, 2)
        self.assertContains(second, 'name="return_filter" value="overdue"')
        self.assertContains(second, 'name="return_page" value="2"')
        self.assertContains(second, 'name="return_to" value="triage"')
        lead = second.context["rows"][0]
        action = reverse("mission_enquiry_action", args=[lead.pk])
        accepted = self.client.post(action, {
            "action": "claim", "return_to": "triage",
            "return_filter": "overdue", "return_page": "2",
        })
        self.assertRedirects(
            accepted, self.url + "?filter=overdue&page=2",
            fetch_redirect_response=False,
        )
        lead.refresh_from_db()
        self.assertEqual(lead.assigned_to_id, self.owner.pk)
        self.assertEqual(EnquiryStaffAction.objects.count(), 1)
        # Repeated action is idempotent and retains the same navigation.
        unchanged = self.client.post(action, {
            "action": "claim", "return_to": "triage",
            "return_filter": "overdue", "return_page": "2",
        })
        self.assertRedirects(
            unchanged, self.url + "?filter=overdue&page=2",
            fetch_redirect_response=False,
        )
        self.assertEqual(EnquiryStaffAction.objects.count(), 1)

    def test_scheduling_and_attested_contact_keep_whitelisted_queue(self):
        self.client.force_login(self.owner)
        action = reverse("mission_enquiry_action", args=[self.past.pk])
        updated = self.client.post(action, {
            "action": "schedule",
            "follow_up_on": (self.today + timedelta(days=5)).isoformat(),
            "return_to": "triage", "return_filter": "overdue", "return_page": "3",
        })
        self.assertRedirects(
            updated, self.url + "?filter=overdue&page=3",
            fetch_redirect_response=False,
        )
        # The lead may leave the overdue list, but the destination is still
        # the user's chosen queue; the GET view clamps obsolete page numbers.
        result = self.client.get(updated["Location"])
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.context["active_filter"], "overdue")
        self.assertEqual(result.context["page_obj"].number, 1)
        contacted = self.client.post(action, {
            "action": "contacted", "contact_confirm": "yes",
            "follow_up_on": (self.today + timedelta(days=6)).isoformat(),
            "return_to": "triage", "return_filter": "upcoming", "return_page": "2",
        })
        self.assertRedirects(
            contacted, self.url + "?filter=upcoming&page=2",
            fetch_redirect_response=False,
        )
        self.past.refresh_from_db()
        self.assertEqual(self.past.stage, "contacted")
        self.assertIsNotNone(self.past.contacted_at)
        self.assertEqual(EnquiryStaffAction.objects.count(), 2)

    def test_return_context_rejects_untrusted_filter_and_page_values(self):
        cases = (
            ("https://evil.example.invalid/", "2"),
            ("overdue&redirect=//evil.example.invalid", "2"),
            ("overdue", "2&next=//evil.example.invalid"),
            ("overdue", "-2"),
            ("overdue", "２"),
            ("overdue", "9" * 100),
            ("<script>alert(1)</script>", "0"),
        )
        self.past.assigned_to = self.owner
        self.past.save(update_fields=["assigned_to"])
        self.client.force_login(self.owner)
        for filter_name, page_number in cases:
            with self.subTest(filter=filter_name, page=page_number):
                result = self.client.post(
                    reverse("mission_enquiry_action", args=[self.past.pk]),
                    {"action": "claim", "return_to": "triage",
                     "return_filter": filter_name,
                     "return_page": page_number},
                )
                self.assertEqual(result.status_code, 302)
                self.assertTrue(result["Location"].startswith(self.url + "?filter="))
                self.assertNotIn("evil.example.invalid", result["Location"])
                self.assertNotIn("<script>", result["Location"])
                self.assertNotIn("&next=", result["Location"])
                self.assertNotIn("page=9", result["Location"])
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_csrf_required_for_triage_claim(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        action = reverse("mission_enquiry_action", args=[self.past.pk])
        denied = client.post(action, {"action": "claim", "return_to": "triage"})
        self.assertEqual(denied.status_code, 403)
        self.past.refresh_from_db()
        self.assertIsNone(self.past.assigned_to_id)
        response = client.get(self.url)
        token = response.cookies["csrftoken"].value
        accepted = client.post(
            action, {"action": "claim", "return_to": "triage"}, HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(accepted.status_code, 302)
        self.assertEqual(EnquiryStaffAction.objects.count(), 1)
