"""Site search visibility, cross-site isolation, navigation and privacy."""
from django.test import TestCase
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.models import StandardPage


class PublicSearchTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Hope Mission Home", slug="hope-mission-home",
        ))
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.hostname = "www.hopeinspiringmission.org"
        self.site.save(update_fields=["root_page", "hostname"])
        self.opts = {"HTTP_HOST": "www.hopeinspiringmission.org"}
        self.ours = self.home.add_child(instance=StandardPage(
            title="Education and community support", slug="education-support",
            summary="Hope empowers communities through education.",
        ))

        foreign_home = root.add_child(instance=HomePage(
            title="Second Nonprofit Site", slug="second-nonprofit",
        ))
        foreign_home.add_child(instance=StandardPage(
            title="Education confidential second site",
            slug="second-site-private-story",
        ))
        draft = self.home.add_child(instance=StandardPage(
            title="Education unfinished draft", slug="unfinished-draft",
        ))
        draft.live = False
        draft.save(update_fields=["live"])
        restricted = self.home.add_child(instance=StandardPage(
            title="Education members-only news", slug="members-only-news",
        ))
        PageViewRestriction.objects.create(
            page=restricted, restriction_type="login",
        )

    def test_real_search_page_renders_inside_main_with_actual_results(self):
        r = self.client.get("/search/", {"query": "Education"}, **self.opts)
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, "search/search.html")
        self.assertContains(r, '<main id="main">')
        self.assertContains(r, "Search results")
        self.assertContains(r, "Education and community support")
        self.assertContains(r, 'href="/education-support/"')
        self.assertContains(r, "1 result for")
        self.assertContains(r, "Explore this page")
        self.assertEqual(r.context["page_obj"].paginator.count, 1)

    def test_never_reveals_drafts_private_pages_or_other_sites(self):
        r = self.client.get("/search/", {"query": "Education"}, **self.opts)
        self.assertContains(r, "Education and community support")
        self.assertNotContains(r, "Education confidential second site")
        self.assertNotContains(r, "Education unfinished draft")
        self.assertNotContains(r, "Education members-only news")
        self.assertNotContains(r, "second-site-private-story")

    def test_pagination_reaches_all_public_results(self):
        for i in range(12):
            self.home.add_child(instance=StandardPage(
                title=f"Community activity number {i:02d}",
                slug=f"community-activity-{i:02d}",
            ))
        a = self.client.get("/search/", {"query": "Community"}, **self.opts)
        b = self.client.get(
            "/search/", {"query": "Community", "page": "2"}, **self.opts
        )
        self.assertEqual(a.context["page_obj"].paginator.count, 13)
        self.assertEqual(len(a.context["search_results"]), 10)
        self.assertEqual(len(b.context["search_results"]), 3)
        self.assertContains(a, "?query=Community&amp;page=2")
        self.assertContains(b, 'rel="prev"')
        self.assertEqual(a.context["page_obj"].number, 1)
        self.assertEqual(b.context["page_obj"].number, 2)

    def test_search_is_noindex_noanalytics_and_no_referrer(self):
        r = self.client.get("/search/", {"query": "Education"}, **self.opts)
        self.assertIn("noindex", r["X-Robots-Tag"])
        self.assertIn("no-store", r["Cache-Control"])
        self.assertEqual(r["Referrer-Policy"], "no-referrer")
        self.assertTrue(r.context["suppress_analytics"])
        self.assertContains(r, 'name="robots" content="noindex,nofollow,noarchive"')
        self.assertNotContains(r, "him-analytics-consent")
        self.assertNotContains(r, "analytics-consent.js")

    def test_empty_short_malformed_and_oversized_inputs_are_handled(self):
        empty = self.client.get("/search/", **self.opts)
        self.assertEqual(empty.status_code, 200)
        self.assertContains(empty, "Start exploring")
        too_short = self.client.get("/search/", {"query": "a"}, **self.opts)
        self.assertContains(too_short, "Enter at least two characters")
        too_long = self.client.get(
            "/search/", {"query": "Education" + "z" * 500}, **self.opts
        )
        self.assertEqual(len(too_long.context["search_query"]), 100)
        self.assertContains(too_long, "limited to the first 100 characters")
        malformed = self.client.get(
            "/search/", {"query": '<script>alert(1)</script>', "page": "oops"},
            **self.opts,
        )
        self.assertEqual(malformed.status_code, 200)
        self.assertNotContains(malformed, "<script>alert(1)</script>")
        self.assertContains(malformed, "&lt;script&gt;")
        self.assertEqual(malformed.context["page_obj"].number, 1)
        self.assertEqual(
            self.client.post("/search/", {"query": "Education"}, **self.opts).status_code,
            405,
        )

    def test_search_accessible_from_main_navigation_and_footer(self):
        r = self.client.get(self.ours.url, **self.opts)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'aria-label="Search Hope Inspiring Mission"')
        self.assertContains(r, "Search the website")
        self.assertContains(r, 'href="/search/"')
