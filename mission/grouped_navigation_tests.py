"""Grouped public header is Wagtail-scoped, private-page safe and accessible."""
import re
from pathlib import Path

from django.test import TestCase
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.context import PUBLIC_NAV_GROUPS
from mission.models import StandardPage
from mission.templatetags.navigation import navigation_group_state


class GroupedNavigationTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Group navigation QA home", slug="grouped-nav-qa",
        ))
        self.pages = {}
        for _, _, slugs in PUBLIC_NAV_GROUPS:
            for slug in slugs:
                self.pages[slug] = self.home.add_child(instance=StandardPage(
                    title=slug.replace("-", " ").title(), slug=slug,
                ))
        self.pages["contact"] = self.home.add_child(instance=StandardPage(
            title="Contact", slug="contact",
        ))
        # This page is deliberately not in the public navigation editorial set.
        self.home.add_child(instance=StandardPage(
            title="Internal editorial appendix", slug="internal-appendix",
        ))
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.hostname = "www.hopeinspiringmission.org"
        site.save(update_fields=["root_page", "hostname"])
        self.host = {"HTTP_HOST": site.hostname}

    @staticmethod
    def navigation(html):
        match = re.search(
            r'<nav class="main-nav"[^>]*>(.*?)</nav>', html, re.DOTALL
        )
        assert match, "main navigation missing"
        return match.group(1)

    def fetch(self, path="/"):
        response = self.client.get(path, **self.host)
        self.assertEqual(response.status_code, 200)
        return response, self.navigation(response.content.decode())

    def test_four_meaningful_parent_menus_replace_ten_flat_links(self):
        response, nav = self.fetch()
        groups = response.context["navigation_groups"]
        self.assertEqual(
            [group["label"] for group in groups],
            ["About", "Our Work", "News & Events", "Get Involved"],
        )
        self.assertEqual(nav.count('<details class="nav-dropdown">'), 4)
        self.assertEqual(nav.count('<summary class="nav-parent'), 4)
        self.assertEqual(nav.count('<ul class="sub-menu"'), 4)
        self.assertEqual(
            [[p.slug for p in group["pages"]] for group in groups],
            [
                ["about-us", "team"],
                ["projects", "causes", "impact"],
                ["news", "events", "gallery"],
                ["volunteer", "partner-with-us"],
            ],
        )
        # Direct, high-conversion actions stay easily reachable.
        for path in ("/", "/contact/", "/search/", "/donate/"):
            self.assertIn(f'href="{path}"', nav)
        self.assertNotIn("internal-appendix", nav)

    def test_every_real_nav_page_has_exactly_one_child_or_direct_link(self):
        _, nav = self.fetch()
        for slug in self.pages:
            self.assertEqual(nav.count(f'href="/{slug}/"'), 1, msg=slug)
        self.assertEqual(nav.count('href="/"'), 1)
        self.assertEqual(nav.count('href="/donate/"'), 1)

    def test_group_parent_and_exact_child_both_visually_selected(self):
        _, nav = self.fetch("/events/")
        self.assertRegex(
            nav, r'<summary class="nav-parent nav-parent--active">News &amp; Events'
        )
        self.assertIn('href="/events/" class="nav-link--active" aria-current="page"', nav)
        self.assertEqual(nav.count('aria-current='), 1)
        self.assertEqual(nav.count("nav-parent--active"), 1)
        self.assertNotIn('href="/news/" class="nav-link--active"', nav)

    def test_article_descendant_selects_news_link_and_parent_not_home(self):
        self.pages["news"].add_child(instance=StandardPage(
            title="New article QA", slug="new-article-qa",
        ))
        _, nav = self.fetch("/news/new-article-qa/")
        self.assertIn('href="/news/" class="nav-link--active" aria-current="location"', nav)
        self.assertEqual(nav.count('aria-current='), 1)
        self.assertIn("nav-parent--active", nav)
        self.assertNotIn('href="/" class="nav-link--active"', nav)

    def test_public_work_has_one_selected_group(self):
        for slug in ("projects", "causes", "impact"):
            _, nav = self.fetch(f"/{slug}/")
            self.assertIn(
                f'href="/{slug}/" class="nav-link--active" aria-current="page"',
                nav, msg=slug,
            )
            self.assertIn("Our Work", nav)
            self.assertEqual(nav.count("nav-parent--active"), 1)
            self.assertEqual(nav.count('aria-current='), 1)

    def test_contact_is_direct_and_not_a_dropdown(self):
        _, nav = self.fetch("/contact/")
        self.assertIn(
            'href="/contact/" class="nav-link--active" aria-current="page"',
            nav,
        )
        self.assertEqual(nav.count("nav-parent--active"), 0)
        self.assertEqual(nav.count('aria-current='), 1)

    def test_restricted_pages_disappear_and_empty_parents_vanish(self):
        for slug in ("about-us", "team", "news"):
            PageViewRestriction.objects.create(
                page=self.pages[slug], restriction_type="login",
            )
        self.pages["projects"].live = False
        self.pages["projects"].save(update_fields=["live"])
        response, nav = self.fetch()
        self.assertEqual(
            [g["label"] for g in response.context["navigation_groups"]],
            ["Our Work", "News & Events", "Get Involved"],
        )
        for forbidden in ("about-us", "team", "news", "projects"):
            self.assertNotIn(f'href="/{forbidden}/"', nav)
            self.assertFalse(any(
                page.slug == forbidden
                for group in response.context["navigation_groups"]
                for page in group["pages"]
            ))

    def test_group_state_helper_is_ancestor_aware_not_url_substring(self):
        page = self.pages["news"]
        self.assertEqual(
            navigation_group_state(page, [self.pages["events"], page]), "active"
        )
        self.assertEqual(
            navigation_group_state(page, [self.pages["causes"]]), ""
        )
        self.assertEqual(navigation_group_state(None, [page]), "")
        self.assertEqual(navigation_group_state(page, []), "")

    def test_mobile_disclosure_and_escape_controls_are_present(self):
        base = Path(__file__).resolve().parent.parent / "himsite/static"
        css = (base / "css/site.css").read_text(encoding="utf-8")
        js = (base / "js/site.js").read_text(encoding="utf-8")
        self.assertIn(".nav-list .nav-dropdown[open]>.sub-menu{display:block}", css)
        self.assertIn(".nav-parent--active", css)
        self.assertIn("@media(max-width:980px)", css)
        self.assertIn("details.nav-dropdown", js)
        self.assertIn("e.key!=='Escape'", js)
        self.assertIn("dropdown.open=false", js)
