"""Offline regression tests for complete first-party image auditing."""
import unittest
from unittest.mock import patch
from io import BytesIO

from audit_public_seo import PageParser, collect_media_paths, check_media_asset


ROOT = "https://www.hopeinspiringmission.org"
DOMAIN = "www.hopeinspiringmission.org"


class PublicMediaAuditTests(unittest.TestCase):
    def collect(self, html, path="/"):
        parser = PageParser()
        parser.feed(html)
        return collect_media_paths(parser, ROOT, path, DOMAIN)

    def test_all_responsive_and_lazy_images_are_collected(self):
        html = """
        <img src="/media/a.jpg"
             srcset="/media/a-2.jpg 2x, /media/a-3.jpg 3x"
             data-src="/media/lazy.png"
             data-srcset="/media/lazy-2.png 2x">
        <img src="/media/a.jpg">
        """
        self.assertEqual(
            self.collect(html),
            {"/media/a.jpg", "/media/a-2.jpg", "/media/a-3.jpg",
             "/media/lazy.png", "/media/lazy-2.png"},
        )

    def test_social_image_refs_and_relative_paths_are_collected(self):
        html = f"""
        <meta property="og:image" content="{ROOT}/media/preview.jpg">
        <meta name="twitter:image" content="/media/social.png">
        <img src="../media/article.jpg">
        """
        self.assertEqual(self.collect(html, "/news/"), {
            "/media/preview.jpg", "/media/social.png", "/media/article.jpg"
        })

    def test_external_and_non_media_paths_cannot_be_audited(self):
        html = """
        <img src="https://evil.example/media/misleading.jpg">
        <img src="//elsewhere.example/media/external.png">
        <img src="/static/logo.svg">
        <img src="data:image/png;base64,aaa">
        <img src="/media/owned.jpg">
        """
        self.assertEqual(self.collect(html), {"/media/owned.jpg"})

    def test_image_check_uses_tiny_range_and_validates_image_type(self):
        class Response:
            status = 206
            headers = {"Content-Type": "image/jpeg"}
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def geturl(self): return ROOT + "/media/hero.jpg"
            def read(self, n): return b"x" if n == 1 else b""

        with patch("audit_public_seo.urlopen", return_value=Response()) as open_mock:
            self.assertIsNone(check_media_asset(ROOT, "/media/hero.jpg", DOMAIN))
            request = open_mock.call_args.args[0]
            self.assertEqual(request.get_header("Range"), "bytes=0-0")

        class WrongType(Response):
            headers = {"Content-Type": "text/html"}
        with patch("audit_public_seo.urlopen", return_value=WrongType()):
            self.assertEqual(
                check_media_asset(ROOT, "/media/hero.jpg", DOMAIN),
                "media response is not an image",
            )

    def test_redirected_media_is_not_trusted(self):
        class Redirected:
            status = 200
            headers = {"Content-Type": "image/jpeg"}
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def geturl(self): return "https://elsewhere.example/a.jpg"
            def read(self, n): return b"x"
        with patch("audit_public_seo.urlopen", return_value=Redirected()):
            self.assertEqual(
                check_media_asset(ROOT, "/media/hero.jpg", DOMAIN),
                "media redirected to a different host",
            )


if __name__ == "__main__":
    unittest.main()
