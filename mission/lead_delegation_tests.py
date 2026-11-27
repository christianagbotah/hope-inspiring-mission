"""Only approved staff receive audited owner delegations in isolated tests."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, TestCase
from unittest.mock import patch
from django.urls import reverse
from mission.models import Enquiry, EnquiryStaffAction


class LeadDelegationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_superuser(username='test-owner', email='owner@example.invalid', password='test-only')
        self.handler = User.objects.create_user(username='test-handler', is_staff=True)
        self.other = User.objects.create_user(username='no-rights', is_staff=True)
        self.handler.user_permissions.add(Permission.objects.get(content_type__app_label='mission', codename='handle_assigned_enquiries'))
        self.handler.user_permissions.add(Permission.objects.get(content_type__app_label='wagtailadmin', codename='access_admin'))
        self.lead = Enquiry.objects.create(kind='contact', name='Synthetic lead', email='visitor@example.invalid', message='Test data')
        self.url = reverse('mission_enquiry_action', args=[self.lead.pk])
        self.client.force_login(self.owner)

    @patch('mission.views.send_mail')
    def test_owner_can_delegate_once_with_audit(self, send_mail):
        info = self.client.get(reverse('mission_lead_triage'))
        self.assertContains(info, 'Assign another staff member')
        self.assertEqual([x.pk for x in info.context['delegate_users']], [self.handler.pk])
        data = {'action':'delegate','assigned_to_id':str(self.handler.pk),'delegation_confirm':'yes','return_to':'triage'}
        result = self.client.post(self.url, data)
        self.assertEqual(result.status_code, 302)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.assigned_to_id, self.handler.pk)
        self.assertEqual(self.lead.stage, 'new')
        self.assertIsNone(self.lead.contacted_at)
        event = EnquiryStaffAction.objects.get()
        self.assertEqual((event.action,event.actor_id,event.delegated_to_id), ('delegate',self.owner.pk,self.handler.pk))
        self.assertEqual(self.client.post(self.url,data).status_code, 409)
        self.assertEqual(EnquiryStaffAction.objects.count(), 1)
        send_mail.assert_not_called()
        self.client.force_login(self.handler)
        desk = self.client.get(reverse('mission_my_followups'))
        self.assertEqual(desk.status_code, 200)
        self.assertContains(desk, 'Synthetic lead')

    @patch('mission.views.send_mail')
    def test_delegation_preserves_owner_queue_without_sending(self, send_mail):
        from datetime import timedelta
        from django.utils import timezone
        self.lead.follow_up_on = timezone.localdate() - timedelta(days=1)
        self.lead.save(update_fields=['follow_up_on'])
        queue = self.client.get(reverse('mission_lead_triage'), {'filter': 'overdue'})
        self.assertEqual(queue.status_code, 200)
        self.assertContains(queue, 'name="return_filter" value="overdue"')
        self.assertContains(queue, 'name="return_page" value="1"')
        result = self.client.post(self.url, {
            'action': 'delegate', 'assigned_to_id': str(self.handler.pk),
            'delegation_confirm': 'yes', 'return_to': 'triage',
            'return_filter': 'overdue', 'return_page': '2',
        })
        self.assertEqual(result.status_code, 302)
        self.assertEqual(result['Location'], reverse('mission_lead_triage') + '?filter=overdue&page=2')
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.assigned_to_id, self.handler.pk)
        self.assertEqual(EnquiryStaffAction.objects.get().action, 'delegate')
        send_mail.assert_not_called()

    def test_rejects_unapproved_target_missing_confirmation_and_invalid_id(self):
        for data in (
            {'action':'delegate','assigned_to_id':str(self.other.pk),'delegation_confirm':'yes'},
            {'action':'delegate','assigned_to_id':str(self.handler.pk)},
            {'action':'delegate','assigned_to_id':'not-an-id','delegation_confirm':'yes'},
        ):
            self.assertEqual(self.client.post(self.url,data).status_code, 400)
        self.lead.refresh_from_db()
        self.assertIsNone(self.lead.assigned_to_id)
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_closed_and_already_assigned_cannot_be_overridden(self):
        data = {'action':'delegate','assigned_to_id':str(self.handler.pk),'delegation_confirm':'yes'}
        self.lead.assigned_to = self.other
        self.lead.save(update_fields=['assigned_to'])
        self.assertEqual(self.client.post(self.url,data).status_code, 409)
        self.lead.assigned_to = None
        self.lead.stage = 'closed'
        self.lead.save(update_fields=['assigned_to','stage'])
        self.assertEqual(self.client.post(self.url,data).status_code, 409)
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_non_owner_cannot_delegate(self):
        self.client.force_login(self.handler)
        response = self.client.post(self.url, {'action':'delegate','assigned_to_id':str(self.other.pk),'delegation_confirm':'yes'})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(EnquiryStaffAction.objects.exists())

    def test_delegation_requires_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        data = {'action':'delegate','assigned_to_id':str(self.handler.pk),'delegation_confirm':'yes'}
        self.assertEqual(browser.post(self.url, data).status_code, 403)
        self.assertFalse(EnquiryStaffAction.objects.exists())
        page = browser.get(reverse('mission_lead_triage'))
        csrf = page.cookies['csrftoken'].value
        self.assertEqual(browser.post(self.url, data, HTTP_X_CSRFTOKEN=csrf).status_code, 302)
        self.assertEqual(EnquiryStaffAction.objects.get().delegated_to_id, self.handler.pk)
