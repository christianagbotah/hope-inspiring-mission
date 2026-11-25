"""Permission, site scope and privacy checks for Wagtail editorial onboarding."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from wagtail.models import Page, Site

from home.models import HomePage
from mission.models import StandardPage


class EditorialWorkspaceTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Our Mission Home", slug="our-mission-home",
        ))
        self.story = self.home.add_child(instance=StandardPage(
            title="Editable Mission Story", slug="mission-story",
        ))
        self.draft = self.home.add_child(instance=StandardPage(
            title="Private Preview Draft", slug="private-preview-draft",
        ))
        self.draft.live = False
        self.draft.save(update_fields=["live"])
        other_home = root.add_child(instance=HomePage(
            title="Second Site Confidential", slug="second-site-confidential",
        ))
        other_home.add_child(instance=StandardPage(
            title="Another Organisation Secrets", slug="organisation-secrets",
        ))
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.save(update_fields=["root_page"])
        self.url = reverse("mission_editorial_workspace")
        self.opts = {"HTTP_HOST": self.site.hostname}
        self.owner = get_user_model().objects.create_superuser(
            username="editor-owner", email="editor-owner@example.invalid",
            password="test-only-password",
        )

    def test_anonymous_and_unprivileged_user_cannot_see_pages(self):
        self.assertEqual(self.client.get(self.url, **self.opts).status_code, 302)
        ordinary = get_user_model().objects.create_user(
            username="not-editor", password="test-only-password",
        )
        self.client.force_login(ordinary)
        self.assertEqual(self.client.get(self.url, **self.opts).status_code, 302)

    def test_staff_without_page_permission_sees_no_page_details(self):
        staff = get_user_model().objects.create_user(
            username="staff-without-editor-rights", password="test-only-password",
            is_staff=True,
        )
        # Wagtail itself requires access_admin before rendering any admin page.
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.url, **self.opts).status_code, 302)
        staff.user_permissions.add(Permission.objects.get(
            content_type__app_label="wagtailadmin", codename="access_admin",
        ))
        response = self.client.get(self.url, **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Editable Mission Story")
        self.assertNotContains(response, "Private Preview Draft")
        self.assertNotContains(response, "Edit website navigation")
        self.assertIn("no-store", response["Cache-Control"])

    def test_owner_sees_only_site_pages_with_edit_actions(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url, **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Editorial Workspace")
        self.assertContains(response, "Edit website navigation")
        self.assertContains(response, "/admin/settings/mission/publicnavigationsettings/")
        self.assertContains(response, "Changes to menu links do not move")
        self.assertContains(response, "Editable Mission Story")
        self.assertContains(response, "Private Preview Draft")
        self.assertContains(response, f"/admin/pages/{self.story.pk}/edit/")
        self.assertNotContains(response, "Another Organisation Secrets")
        self.assertNotContains(response, "Second Site Confidential")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])

    def test_staff_with_navigation_settings_permission_gets_shortcut(self):
        editor = get_user_model().objects.create_user(
            username="menu-settings-editor", password="test-only-password",
            is_staff=True,
        )
        for label, codename in (
            ("wagtailadmin", "access_admin"),
            ("mission", "change_publicnavigationsettings"),
        ):
            editor.user_permissions.add(Permission.objects.get(
                content_type__app_label=label, codename=codename,
            ))
        self.client.force_login(editor)
        response = self.client.get(self.url, **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit website navigation")
        self.assertNotContains(response, "Private Preview Draft")

    def test_draft_never_has_a_public_view_link(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url, **self.opts)
        row = next(item for item in response.context["pages"]
                   if item["id"] == self.draft.pk)
        self.assertFalse(row["is_live"])
        self.assertIsNone(row["public_url"])
        self.assertIn("Save draft", response.content.decode())
        self.assertIn("Preview", response.content.decode())

    def test_search_only_finds_approved_site_page(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            self.url, {"q": "mission story"}, **self.opts,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["pages"]), 1)
        self.assertEqual(response.context["pages"][0]["id"], self.story.pk)
        self.assertNotContains(response, "Private Preview Draft")

    def test_search_query_is_escaped_and_get_only(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            self.url, {"q": "<script>alert(1)</script>"}, **self.opts,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")
        posted = self.client.post(self.url, {"q": "test"}, **self.opts)
        self.assertEqual(posted.status_code, 405)
