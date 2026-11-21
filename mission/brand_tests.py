"""Branding regression tests: one CMS setting governs every logo entry point."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import TestCase, override_settings
from wagtail.images import get_image_model
from wagtail.models import Page, Site

from home.models import HomePage
from mission.models import SiteIdentity


class SiteBrandTests(TestCase):
    def setUp(self):
        self.site = Site.objects.get(is_default_site=True)
        root = Page.get_first_root_node()
        home = root.add_child(instance=HomePage(
            title="Hope Inspiring Mission", slug="test-brand-home"
        ))
        self.site.root_page = home
        self.site.hostname = "www.hopeinspiringmission.org"
        self.site.save(update_fields=["root_page", "hostname"])
        self.identity = SiteIdentity.for_site(self.site)
        self.request_host = {"HTTP_HOST": self.site.hostname}

    def test_cms_logo_and_favicon_power_header_footer_and_browser_icons(self):
        with TemporaryDirectory(prefix="him-brand-test-") as temp_dir:
            image_dir = Path(temp_dir) / "original_images"
            image_dir.mkdir()
            shutil.copyfile(
                Path(__file__).resolve().parent.parent
                / "himsite/static/img/tree-emblem.png",
                image_dir / "tree-test.png",
            )
            with override_settings(MEDIA_ROOT=temp_dir):
                image = get_image_model().objects.create(
                    title="Hope Inspiring Mission tree mark",
                    file="original_images/tree-test.png",
                    width=512,
                    height=512,
                )
                self.identity.site_logo = image
                self.identity.site_favicon = image
                self.identity.save(update_fields=["site_logo", "site_favicon"])
                response = self.client.get("/", **self.request_host)
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertIn('class="site-tree-logo" src="/media/images/', html)
                self.assertIn('class="footer-tree-logo" src="/media/images/', html)
                self.assertIn('rel="icon" type="image/png" sizes="64x64"', html)
                self.assertIn('rel="apple-touch-icon" sizes="180x180"', html)
                self.assertIn(
                    'rel="shortcut icon" type="image/png" href="/media/images/',
                    html,
                )

    def test_legacy_static_branding_is_retained_until_cms_assets_are_selected(self):
        response = self.client.get("/", **self.request_host)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('class="site-tree-logo" src="/static/img/tree-emblem.', html)
        self.assertIn('class="footer-tree-logo" src="/static/img/tree-emblem.', html)
        self.assertIn('rel="shortcut icon" href="/static/img/favicon.', html)
