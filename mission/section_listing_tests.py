"""Public section pagination, publication restrictions and honest event chronology."""
from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.models import ArticlePage, EventPage, SectionIndexPage, StandardPage


class SectionListingTests(TestCase):
    def setUp(self):
        self.host = "www.hopeinspiringmission.org"
        self.opts = {"HTTP_HOST": self.host}
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Mission Home", slug="mission-home",
        ))
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.hostname = self.host
        site.save(update_fields=["root_page", "hostname"])
        self.events = self.home.add_child(instance=SectionIndexPage(
            title="Mission Events", slug="mission-events",
            section_kind="events",
        ))
        self.news = self.home.add_child(instance=SectionIndexPage(
            title="Mission News", slug="mission-news",
            section_kind="news",
        ))
        self.general = self.home.add_child(instance=SectionIndexPage(
            title="Projects", slug="projects",
            section_kind="programs",
        ))

    def add_event(self, title, when):
        return self.events.add_child(instance=EventPage(
            title=title,
            slug=title.lower().replace(" ", "-"),
            start_date=when,
            summary="A published mission activity.",
        ))

    def test_events_distinguish_scheduled_earlier_and_undated(self):
        self.add_event("Earlier Event", timezone.now() - timedelta(days=19))
        undated = self.add_event("Undated Archive", None)
        self.add_event("Scheduled Programme", timezone.now() + timedelta(days=12))
        self.add_event("Today Community Forum", timezone.now() + timedelta(hours=1))
        response = self.client.get(self.events.url, **self.opts)
        self.assertEqual(response.status_code, 200)
        groups = response.context["event_groups"]
        self.assertEqual([g["title"] for g in groups], [
            "Scheduled events", "Earlier events", "Events without published dates",
        ])
        self.assertEqual(
            [[item.title for item in g["cards"]] for g in groups],
            [
                ["Today Community Forum", "Scheduled Programme"],
                ["Earlier Event"],
                ["Undated Archive"],
            ],
        )
        self.assertContains(response, "Date not published")
        self.assertContains(response, "The mission has not published a date")
        self.assertNotContains(response, "Date to be announced")
        self.assertContains(response, 'datetime="')
        self.assertContains(response, undated.title)
        self.assertContains(response, "Showing 1–4 of 4 published items")

    def test_pagination_reaches_more_than_first_twelve(self):
        for i in range(15):
            self.general.add_child(instance=StandardPage(
                title=f"Public project {i:02d}",
                slug=f"public-project-{i:02d}",
            ))
        p1 = self.client.get(self.general.url, **self.opts)
        p2 = self.client.get(self.general.url + "?page=2", **self.opts)
        self.assertEqual(p1.status_code, 200)
        self.assertEqual(p2.status_code, 200)
        self.assertEqual(p1.context["page_obj"].paginator.count, 15)
        self.assertEqual(len(p1.context["cards"]), 12)
        self.assertEqual(len(p2.context["cards"]), 3)
        self.assertContains(p1, 'rel="next"')
        self.assertContains(p2, 'rel="prev"')
        self.assertContains(p2, "Page 2 of 2")
        self.assertContains(p2, "Showing 13–15 of 15")

    def test_event_groups_keep_correct_names_after_pagination(self):
        base = timezone.now()
        for i in range(14):
            self.add_event(f"Scheduled Event {i:02d}", base + timedelta(days=i + 1))
        self.add_event("Past Event", base - timedelta(days=2))
        self.add_event("No Date Record", None)
        second = self.client.get(self.events.url + "?page=2", **self.opts)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            [group["title"] for group in second.context["event_groups"]],
            ["Scheduled events", "Earlier events", "Events without published dates"],
        )
        self.assertEqual(
            [len(group["cards"]) for group in second.context["event_groups"]],
            [2, 1, 1],
        )
        self.assertContains(second, "Page 2 of 2")

    def test_unpublished_and_restricted_pages_never_appear_in_sections(self):
        visible = self.general.add_child(instance=StandardPage(
            title="Available project", slug="available-project",
        ))
        draft = self.general.add_child(instance=StandardPage(
            title="Confidential planning record", slug="secret-draft",
        ))
        draft.live = False
        draft.save(update_fields=["live"])
        protected = self.general.add_child(instance=StandardPage(
            title="Restricted project board", slug="private-board",
        ))
        PageViewRestriction.objects.create(
            page=protected, restriction_type="login",
        )
        response = self.client.get(self.general.url, **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertEqual([item.pk for item in response.context["cards"]], [visible.pk])
        self.assertNotContains(response, draft.title)
        self.assertNotContains(response, protected.title)

    def test_news_is_sorted_by_published_editorial_date(self):
        old = self.news.add_child(instance=ArticlePage(
            title="Old article", slug="old-article",
            published_date=date(2022, 1, 5),
        ))
        newer = self.news.add_child(instance=ArticlePage(
            title="Newest article", slug="newest-article",
            published_date=date(2026, 6, 5),
        ))
        response = self.client.get(self.news.url, **self.opts)
        self.assertEqual([item.pk for item in response.context["cards"]],
                         [newer.pk, old.pk])

    def test_bad_page_parameters_never_echo_or_break_layout(self):
        self.add_event("Event One", None)
        for value in ("xyz", "-5", "99999", "<script>alert(1)</script>"):
            with self.subTest(value=value):
                r = self.client.get(self.events.url, {"page": value}, **self.opts)
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.context["page_obj"].number, 1)
                self.assertNotContains(r, "<script>alert(1)</script>")

    def test_empty_section_is_not_presented_as_upcoming(self):
        response = self.client.get(self.events.url, **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "There are no published items")
        self.assertNotContains(response, "Scheduled events")
