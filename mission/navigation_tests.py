"""Public navigation must visibly and semantically track Wagtail current pages."""
import re
from pathlib import Path

from django.test import TestCase
from wagtail.models import Page, Site

from home.models import HomePage
from mission.models import DonationPage, SectionIndexPage, StandardPage
from mission.templatetags.navigation import navigation_state


class NavigationStateTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Hope Navigation Home", slug="navigation-home"
        ))
        self.news = self.home.add_child(instance=SectionIndexPage(
            title="News", slug="news", section_kind="news"
        ))
        self.article = self.news.add_child(instance=StandardPage(
            title="Community Learning Update", slug="community-learning-update"
        ))
        self.projects = self.home.add_child(instance=SectionIndexPage(
            title="Projects", slug="projects", section_kind="programs"
        ))
        self.project = self.projects.add_child(instance=StandardPage(
            title="School Supplies Project", slug="school-supplies-project"
        ))
        self.donate = self.home.add_child(instance=DonationPage(
            title="Donate", slug="donate"
        ))
        self.newsletter = self.home.add_child(instance=StandardPage(
            title="Newsletter", slug="newsletter"
        ))
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.hostname = "www.hopeinspiringmission.org"
        site.save(update_fields=["root_page", "hostname"])
        self.host = {"HTTP_HOST": site.hostname}

    @staticmethod
    def header_menu(html):
        match = re.search(
            r'<nav class="main-nav"[^>]*>(.*?)</nav>', html, re.DOTALL
        )
        assert match is not None, "Expected public navigation element"
        return match.group(1)

    @staticmethod
    def link_tag(nav, href):
        match = re.search(
            rf'<a\b[^>]*href="{re.escape(href)}"[^>]*>',
            nav,
        )
        assert match is not None, f"Expected navigation link to {href}"
        return match.group(0)

    def menu_for(self, path):
        response = self.client.get(path, **self.host)
        self.assertEqual(response.status_code, 200)
        return self.header_menu(response.content.decode())

    def test_home_is_current_only_on_homepage(self):
        nav = self.menu_for("/")
        self.assertIn('aria-current="page"', self.link_tag(nav, "/"))
        self.assertIn('nav-link--active', self.link_tag(nav, "/"))
        self.assertNotIn('aria-current=', self.link_tag(nav, "/news/"))
        self.assertEqual(nav.count("aria-current="), 1)

    def test_news_section_exact_match_and_article_ancestor(self):
        nav = self.menu_for("/news/")
        self.assertIn('aria-current="page"', self.link_tag(nav, "/news/"))
        self.assertEqual(nav.count("aria-current="), 1)
        nav = self.menu_for("/news/community-learning-update/")
        self.assertIn('aria-current="location"', self.link_tag(nav, "/news/"))
        self.assertNotIn("aria-current=", self.link_tag(nav, "/"))
        self.assertNotIn("aria-current=", self.link_tag(nav, "/projects/"))
        self.assertEqual(nav.count("aria-current="), 1)

    def test_nested_projects_keep_projects_selected_not_news(self):
        nav = self.menu_for("/projects/school-supplies-project/")
        self.assertIn('aria-current="location"', self.link_tag(nav, "/projects/"))
        self.assertNotIn("aria-current=", self.link_tag(nav, "/news/"))
        self.assertEqual(nav.count("aria-current="), 1)

    def test_donate_cta_is_selected_only_on_donation_page(self):
        nav = self.menu_for("/donate/")
        self.assertIn('aria-current="page"', self.link_tag(nav, "/donate/"))
        self.assertNotIn("aria-current=", self.link_tag(nav, "/"))
        self.assertEqual(nav.count("aria-current="), 1)

    def test_no_false_positive_for_news_and_newsletter(self):
        nav = self.menu_for("/newsletter/")
        self.assertNotIn("aria-current=", self.link_tag(nav, "/news/"))
        self.assertNotIn("aria-current=", self.link_tag(nav, "/"))
        self.assertEqual(nav.count("aria-current="), 0)

    def test_tree_matching_exact_descendant_and_unrelated(self):
        self.assertEqual(navigation_state(self.home, self.home), "page")
        self.assertEqual(navigation_state(self.article, self.home, True), "")
        self.assertEqual(navigation_state(self.article, self.news), "location")
        self.assertEqual(navigation_state(self.article, self.projects), "")
        self.assertEqual(navigation_state(self.newsletter, self.news), "")
        self.assertEqual(navigation_state(None, self.news), "")
        self.assertEqual(navigation_state(self.news, None), "")

    def test_active_css_is_present_for_desktop_and_mobile(self):
        css = (
            Path(__file__).resolve().parent.parent
            / "himsite/static/css/site.css"
        ).read_text(encoding="utf-8")
        self.assertIn(".nav-list>li>a[aria-current]", css)
        self.assertIn(".nav-list>li>a[aria-current]::after", css)
        self.assertIn("@media(max-width:980px){\n.nav-list>li>a[aria-current]", css)
        self.assertIn("border-left:4px solid #0d685f", css)
        self.assertNotIn(".current-menu-item", css)
