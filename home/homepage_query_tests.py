"""Homepage ORM regressions: preserve live editorial updates without N+1s."""
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image as PILImage
from django.core.files.base import ContentFile
from django.db import connection
from django.test import RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from wagtail.images import get_image_model
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomeHeroSlide, HomePage
from mission.models import ProgramPage, SectionIndexPage


class HomepageQueryTests(TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory(prefix="hope-home-qa-")
        self.addCleanup(self.tempdir.cleanup)
        media_override = override_settings(MEDIA_ROOT=self.tempdir.name)
        media_override.enable()
        self.addCleanup(media_override.disable)
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Homepage performance QA", slug="home-performance-qa"
        ))
        self.home.save_revision().publish()
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.save(update_fields=["root_page"])
        image_bytes = BytesIO()
        PILImage.new("RGB", (64, 64), color=(38, 108, 80)).save(
            image_bytes, format="PNG"
        )
        self.image = get_image_model().objects.create(
            title="Synthetic preview, only in test database",
            file=ContentFile(image_bytes.getvalue(), name="test-home-picture.png"),
        )
        for number in range(3):
            HomeHeroSlide.objects.create(
                page=self.home, image=self.image, sort_order=number,
                heading=f"Slide {number+1}",
            )
        self.projects = self.home.add_child(instance=SectionIndexPage(
            title="Projects", slug="projects", section_kind="programs"
        ))
        self.projects.save_revision().publish()
        self.program = self.projects.add_child(instance=ProgramPage(
            title="Synthetic approved programme", slug="approved-programme",
            cover_image=self.image, summary="A test-only programme.",
        ))
        self.program.save_revision().publish()
        self.request = RequestFactory().get(
            "/", secure=True, HTTP_HOST=site.hostname
        )
        self.request.site = site

    def test_hero_is_loaded_once_and_image_relationships_are_preloaded(self):
        with CaptureQueriesContext(connection) as queries:
            context = self.home.get_context(self.request)
        slide_queries = [
            item for item in queries if "home_homeheroslide" in item["sql"].lower()
        ]
        self.assertEqual(len(slide_queries), 1)
        self.assertEqual(len(context["hero_slides"]), 3)
        self.assertIs(context["first_hero_slide"], context["hero_slides"][0])
        self.assertIs(context["last_hero_slide"], context["hero_slides"][-1])
        with CaptureQueriesContext(connection) as extra:
            self.assertEqual(
                [slide.image.title for slide in context["hero_slides"]],
                [self.image.title] * 3,
            )
        self.assertEqual(len(extra), 0, "hero image access must not cause N+1s")

    def test_full_hero_render_keeps_all_slides_preloads_and_controls(self):
        response = self.client.get(
            "/", secure=True, HTTP_HOST=self.request.site.hostname
        )
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Slide 1", html)
        self.assertIn("Slide 2", html)
        self.assertIn("Slide 3", html)
        self.assertIn('aria-label="1 of 3: Slide 1"', html)
        self.assertIn("01 / 03", html)
        self.assertIn("hero-pagination", html)
        self.assertIn("fetchpriority", html)
        self.assertIn("fill-900x1080", html)

    def test_featured_card_images_are_loaded_without_extra_queries(self):
        context = self.home.get_context(self.request)
        cards = list(context["projects"])
        self.assertEqual(len(cards), 1)
        with CaptureQueriesContext(connection) as extra:
            self.assertEqual(cards[0].cover_image.title, self.image.title)
            self.assertEqual(cards[0].content_type.model, "programpage")
        self.assertEqual(len(extra), 0)

    def test_draft_or_restricted_projects_never_reappear_in_featured_cards(self):
        draft = self.projects.add_child(instance=ProgramPage(
            title="Unpublished Programme", slug="draft-programme",
            cover_image=self.image,
        ))
        draft.live = False
        draft.save(update_fields=["live"])
        PageViewRestriction.objects.create(
            page=self.program, restriction_type="login",
        )
        context = self.home.get_context(self.request)
        self.assertEqual(list(context["projects"]), [])
