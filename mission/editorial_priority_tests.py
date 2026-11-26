"""Private permission-scoped editorial suggestions: no content writes."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse
from wagtail.models import GroupPagePermission, Page, Site

from home.models import HomePage
from mission.models import ArticlePage, CampaignPage, SectionIndexPage


class EditorialPriorityQueueTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Test Mission", slug="editorial-priority-test",
        ))
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.save(update_fields=["root_page"])
        self.opts = {"HTTP_HOST": self.site.hostname}
        news = self.home.add_child(instance=SectionIndexPage(
            title="News team", slug="news", section_kind="news",
        ))
        campaign_section = self.home.add_child(instance=SectionIndexPage(
            title="Fundraising", slug="causes", section_kind="campaigns",
        ))
        self.article = news.add_child(instance=ArticlePage(
            title="Public community update", slug="public-update",
        ))
        self.article.save_revision().publish()
        self.campaign = campaign_section.add_child(instance=CampaignPage(
            title="A funded campaign", slug="public-campaign",
        ))
        self.campaign.save_revision().publish()
        self.draft = news.add_child(instance=ArticlePage(
            title="Unpublished sensitive work", slug="sensitive-draft",
        ))
        self.draft.unpublish()
        other_home = root.add_child(instance=HomePage(
            title="Different nonprofit confidential", slug="other-private-site",
        ))
        other_news = other_home.add_child(instance=SectionIndexPage(
            title="Other site news", slug="other-news", section_kind="news",
        ))
        other_news.add_child(instance=ArticlePage(
            title="Foreign sensitive editorial plan", slug="foreign-plan",
        ))
        self.admin = get_user_model().objects.create_superuser(
            username="priority-owner", email="priority-owner@example.invalid", password="test-only",
        )
        self.url = reverse("mission_editorial_workspace")
        self.news_section = news

    def test_owner_only_sees_live_editable_site_pages_in_priority_filter(self):
        self.client.force_login(self.admin)
        before = Page.objects.count()
        result = self.client.get(self.url, {"status": "attention"}, **self.opts)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.context["needs_attention_count"], 2)
        self.assertEqual([p["id"] for p in result.context["pages"]], [
            self.campaign.pk, self.article.pk,
        ])
        self.assertContains(result, "Review suggested improvements")
        self.assertContains(result, "Write a custom search description")
        self.assertContains(result, "Strengthen the public summary")
        self.assertContains(result, "Choose a suitable cover photograph")
        self.assertContains(result, f"/admin/pages/{self.article.pk}/edit/")
        self.assertNotContains(result, "Unpublished sensitive work")
        self.assertNotContains(result, "Foreign sensitive editorial plan")
        self.assertEqual(Page.objects.count(), before)
        self.assertIn("no-store", result["Cache-Control"])
        self.assertIn("noindex", result["X-Robots-Tag"])

    def test_search_and_status_filter_do_not_leak_another_site(self):
        self.client.force_login(self.admin)
        filtered = self.client.get(self.url, {"q": "community", "status": "attention"}, **self.opts)
        self.assertEqual([p["id"] for p in filtered.context["pages"]], [self.article.pk])
        invalid = self.client.get(self.url, {"status": "another-site"}, **self.opts)
        self.assertEqual(invalid.context["status"], "all")
        foreign = self.client.get(self.url, {"q": "Foreign", "status": "attention"}, **self.opts)
        self.assertEqual(foreign.context["pages"], [])
        self.assertEqual(foreign.context["needs_attention_count"], 2)
        self.assertNotContains(foreign, "Foreign sensitive editorial plan")

    def test_news_editor_cannot_see_fundraising_or_foreign_opportunities(self):
        user = get_user_model().objects.create_user(
            username="news-only-priority", is_staff=True, password="test-only",
        )
        user.user_permissions.add(Permission.objects.get(
            content_type__app_label="wagtailadmin", codename="access_admin",
        ))
        grp = Group.objects.create(name="priority-news-only")
        GroupPagePermission.objects.create(
            group=grp, page=self.news_section,
            permission=Permission.objects.get(
                content_type__app_label="wagtailcore", codename="change_page",
            ),
        )
        user.groups.add(grp)
        self.client.force_login(user)
        page = self.client.get(self.url, {"status": "attention"}, **self.opts)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.context["needs_attention_count"], 1)
        self.assertEqual([x["id"] for x in page.context["pages"]], [self.article.pk])
        self.assertNotContains(page, "A funded campaign")
        self.assertNotContains(page, "Foreign sensitive editorial plan")

    def test_no_permissioned_pages_never_show_others_recommendations(self):
        user = get_user_model().objects.create_user(
            username="no-edit-priority", is_staff=True, password="test-only",
        )
        user.user_permissions.add(Permission.objects.get(
            content_type__app_label="wagtailadmin", codename="access_admin",
        ))
        self.client.force_login(user)
        result = self.client.get(self.url, {"status": "attention"}, **self.opts)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.context["needs_attention_count"], 0)
        self.assertEqual(result.context["pages"], [])
        self.assertNotContains(result, "Public community update")
        self.assertNotContains(result, "A funded campaign")
