"""CSS regression for Lighthouse-identified public contrast and touch targets.

Checks the known foreground/background color pairs that were flagged by the
real Chrome mobile/desktop audit. WCAG 2.x contrast for normal text >= 4.5:1.
This is not a full accessibility certification.
"""
import re
import unittest
from pathlib import Path


CSS = (Path(__file__).resolve().parent.parent /
       "himsite/static/css/site.css").read_text(encoding="utf-8")


def declaration(selector, property_name):
    pattern = re.escape(selector) + r"\{([^{}]*)\}"
    matches = re.findall(pattern, CSS)
    if not matches:
        raise AssertionError(f"Missing CSS selector: {selector}")
    for declarations in matches:
        property_match = re.search(
            r"(?:^|;)\s*" + re.escape(property_name) + r"\s*:\s*([^;{}]+)",
            declarations,
        )
        if property_match is not None:
            return property_match.group(1).strip()
    raise AssertionError(f"Missing {property_name} in {selector}")


def rgb(color):
    assert re.fullmatch(r"#[0-9a-fA-F]{6}", color)
    return [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]


def luminance(color):
    channels = [
        c/12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4
        for c in rgb(color)
    ]
    return sum(c*w for c, w in zip(channels, (0.2126, 0.7152, 0.0722)))


def contrast_ratio(foreground, background):
    bright, dark = sorted(
        (luminance(foreground), luminance(background)),
        reverse=True,
    )
    return (bright+0.05)/(dark+0.05)


class PublicContrastTouchTests(unittest.TestCase):
    def test_known_body_text_paper_and_pale_panels_exceed_45_ratio(self):
        # Original Lighthouse baseline: --slate #667780 on #f6f9f7
        # measured only 4.38:1, below the normal-text minimum.
        fg = declaration(":root", "--slate")
        for background in ("#ffffff", "#f6f9f7", "#f6f9f6"):
            with self.subTest(background=background):
                self.assertGreaterEqual(contrast_ratio(fg, background), 4.5)

    def test_home_quick_actions_and_breadcrumb_and_legacy_note(self):
        pairs = (
            (declaration(".quick-item small", "color"), "#ffffff"),
            (declaration(".breadcrumb", "color"), "#edf4ed"),
            (declaration(".breadcrumb a", "color"), "#edf4ed"),
            (declaration(".legacy-note", "color"), "#ffffff"),
        )
        for text_color, background in pairs:
            with self.subTest(text_color=text_color, background=background):
                self.assertGreaterEqual(contrast_ratio(text_color, background), 4.5)

    def test_checkbox_has_24px_target_and_newsletter_separation(self):
        selector = ".him-form .check-label input[type=checkbox]"
        self.assertGreaterEqual(int(declaration(selector, "width").removesuffix("px")), 24)
        self.assertGreaterEqual(int(declaration(selector, "height").removesuffix("px")), 24)
        self.assertEqual(declaration(selector, "margin-top"), "0")
        label = ".newsletter-box .him-form .check-label"
        self.assertGreaterEqual(
            int(declaration(label, "min-height").removesuffix("px")), 44
        )
        spacing = declaration(label, "margin")
        self.assertEqual(spacing, "13px 0 15px")


if __name__ == "__main__":
    unittest.main()
