"""The graphical Wagtail menu can never bypass publication or site access."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.models import PublicNavigationSettings, StandardPage


class EditablePublicNavigationTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Editorial navigation QA", slug="edit-nav-home"
        ))
        self.pages = {}
        for slug in (
            "about-us", "team", "projects", "causes", "impact",
            "news", "events", "gallery", "volunteer", "partner-with-us",
            "contact", "donate", "privacy-policy",
        ):
            self.pages[slug] = self.home.add_child(instance=StandardPage(
                title=slug.replace("-", " ").title(), slug=slug
            ))
        other_home = root.add_child(instance=HomePage(
            title="Unrelated site", slug="unrelated-nav-site"
        ))
        self.other_page = other_home.add_child(instance=StandardPage(
            title="Other site's private programme", slug="not-our-programme"
        ))
        self.nested = self.pages["news"].add_child(instance=StandardPage(
            title="Nested story", slug="nested-story"
        ))
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.hostname = "www.hopeinspiringmission.org"
        self.site.save(update_fields=["root_page", "hostname"])
        self.host = {"HTTP_HOST": self.site.hostname}

    def set_menu(self, *groups):
        setting, _ = PublicNavigationSettings.objects.get_or_create(
            site=self.site
        )
        setting.menu_groups = [
            ("group", {"label": label, "pages": pages})
            for label, pages in groups
        ]
        setting.full_clean()
        setting.save()
        return setting

    def public_menu(self, path="/"):
        response = self.client.get(path, **self.host)
        self.assertEqual(response.status_code, 200)
        return response.context["navigation_groups"], response.content.decode()

    def test_empty_setting_preserves_reviewed_four_parent_groups(self):
        PublicNavigationSettings.objects.create(site=self.site)
        groups, html = self.public_menu()
        self.assertEqual(
            [group["label"] for group in groups],
            ["About", "Our Work", "News & Events", "Get Involved"]
        )
        self.assertIn('href="/projects/"', html)

    def test_custom_page_chooser_controls_group_labels_order_and_links(self):
        self.set_menu(
            ("Explore", [self.pages["events"], self.pages["news"]]),
            ("Make a Difference", [self.pages["partner-with-us"], self.pages["volunteer"]])
        )
        saved = PublicNavigationSettings.objects.get(site=self.site)
        print("NAV_DEBUG_RAW", repr(saved.menu_groups.raw_data), flush=True)
        print("NAV_DEBUG_BLOCKS", [
            (b.block_type, repr(b.value), type(b.value).__name__)
            for b in saved.menu_groups
        ], flush=True)
        print("NAV_DEBUG_PAGES", [
            [(type(x).__name__, repr(x)) for x in b.value.get("pages", [])]
            for b in saved.menu_groups
        ], flush=True)
        groups, html = self.public_menu("/events/")
        self.assertEqual(
            [g["label"] for g in groups],
            ["Explore", "Make a Difference"]
        )
        self.assertEqual(
            [[p.slug for p in g["pages"]] for g in groups],
            [["events", "news"], ["partner-with-us", "volunteer"]]
        )
        self.assertNotIn('href="/projects/"', html.split('<nav class="main-nav"')[1].split("</nav>")[0])
        self.assertIn('summary class="nav-parent nav-parent--active">Explore', html)
        self.assertIn('aria-current="page"', html)
        for direct_link in ("/", "/contact/", "/donate/", "/search/"):
            self.assertIn(f'href="{direct_link}"', html)

    def test_restricted_and_unpublished_page_choices_never_become_public(self):
        PageViewRestriction.objects.create(
            page=self.pages["events"], restriction_type="login"
        )
        self.pages["news"].live = False
        self.pages["news"].save(update_fields=["live"])
        self.set_menu(("Updates", [self.pages["events"], self.pages["news"], self.pages["gallery"]]))
        groups, html = self.public_menu()
        self.assertEqual([[p.slug for p in g["pages"]] for g in groups], [["gallery"]])
        nav = html.split('<nav class="main-nav"')[1].split("</nav>")[0]
        self.assertNotIn('href="/events/"', nav)
        self.assertNotIn('href="/news/"', nav)

    def test_cross_site_nested_reserved_and_duplicate_page_choices_are_ignored(self):
        self.set_menu(
            ("Useful", [
                self.other_page, self.nested, self.pages["contact"],
                self.pages["donate"], self.pages["projects"], self.pages["projects"]
            ]),
            ("More", [self.pages["projects"], self.pages["gallery"]]),
        )
        groups, html = self.public_menu()
        self.assertEqual([[p.slug for p in g["pages"]] for g in groups],
                         [["projects"], ["gallery"]])
        nav = html.split('<nav class="main-nav"')[1].split("</nav>")[0]
        self.assertEqual(nav.count('href="/projects/"'), 1)
        self.assertEqual(nav.count('href="/contact/"'), 1)
        self.assertEqual(nav.count('href="/donate/"'), 1)
        self.assertNotIn("not-our-programme", nav)
        self.assertNotIn("nested-story", nav)

    def test_empty_groups_are_hidden_instead_of_making_broken_parent_links(self):
        self.set_menu(("Not public", [self.other_page]), ("Our Stories", [self.pages["news"]]))
        groups, _ = self.public_menu()
        self.assertEqual([g["label"] for g in groups], ["Our Stories"])

    def test_more_than_four_groups_is_rejected_for_readable_header(self):
        setting = PublicNavigationSettings(
            site=self.site,
            menu_groups=[("group", {"label": "Group", "pages": [self.pages["news"]]})] * 5,
        )
        with self.assertRaises(ValidationError):
            setting.full_clean()

    def test_wagtail_graphical_settings_are_restricted_to_staff(self):
        url = "/admin/settings/mission/publicnavigationsettings/"
        anonymous = self.client.get(url, **self.host)
        self.assertIn(anonymous.status_code, (302, 403))
        owner = get_user_model().objects.create_superuser(
            username="navigation-settings-owner",
            password="only-a-test-password",
            email="nav-qa@example.invalid",
        )
        self.client.force_login(owner)
        # Wagtail resolves this alias to its site-instance editor URL.
        response = self.client.get(url, follow=True, **self.host)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public navigation")
        self.assertContains(response, "menu_groups")
