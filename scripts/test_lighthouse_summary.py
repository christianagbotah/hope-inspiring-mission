"""Offline, deterministic tests for the public Lighthouse score interpreter."""
import json
import unittest
from copy import deepcopy

import summarize_lighthouse as audit


def sample():
    return {
        "finalUrl": "https://www.hopeinspiringmission.org/",
        "categories": {
            key: {
                "score": 0.92,
                "auditRefs": [{"id": "color-contrast", "weight": 3}],
            }
            for key, _ in audit.CATEGORIES
        },
        "audits": {
            "color-contrast": {
                "title": "Background and foreground colors have sufficient contrast",
                "score": 0.5,
                "scoreDisplayMode": "binary",
            },
            "largest-contentful-paint": {"displayValue": "3.1 s"},
            "cumulative-layout-shift": {"displayValue": "0.015"},
            "total-blocking-time": {"displayValue": "20 ms"},
        },
    }


class LighthouseSummaryTests(unittest.TestCase):
    def test_scores_metrics_and_titled_audit_findings(self):
        result = audit.summarize(sample(), "homepage mobile")
        self.assertEqual(result["scores"]["performance"], 92)
        self.assertEqual(result["metrics"]["LCP"], "3.1 s")
        self.assertEqual(result["metrics"]["CLS"], "0.015")
        self.assertIn("contrast", result["top_diagnostics"]["accessibility"][0])

    def test_failed_navigation_never_masquerades_as_success(self):
        bad = sample()
        bad["runtimeError"] = {"code": "NO_FCP"}
        with self.assertRaises(audit.ReportError):
            audit.summarize(bad, "homepage")

    def test_missing_categories_and_non_numeric_scores_rejected(self):
        for bad_score in (None, True, float("nan"), "0.96", -0.01, 1.2):
            with self.subTest(score=bad_score):
                bad = sample()
                bad["categories"]["seo"]["score"] = bad_score
                with self.assertRaises(audit.ReportError):
                    audit.summarize(bad, "homepage")

    def test_low_scores_are_advisory_and_not_certification(self):
        bad = sample()
        bad["categories"]["performance"]["score"] = 0.5
        bad["categories"]["accessibility"]["score"] = 0.72
        result = audit.summarize(bad, "homepage mobile")
        self.assertIn("performance", result["targets_for_review"])
        self.assertIn("accessibility", result["targets_for_review"])
        text = audit.render_markdown([result])
        self.assertIn("not a WCAG certification", text)
        self.assertIn("real-user Core Web Vitals", text)
        self.assertIn("keyboard and screen-reader review", text)

    def test_no_page_source_or_dom_content_in_summary(self):
        bad = sample()
        bad["audits"]["color-contrast"]["details"] = {
            "items": [{"node": {"snippet": "Private user email sensitive@example.org"}}]
        }
        result = audit.summarize(bad, "homepage")
        rendered = json.dumps(result)
        self.assertNotIn("sensitive@example.org", rendered)
        self.assertNotIn("snippet", rendered)

    def test_metrics_missing_is_named_unmeasured_not_zero(self):
        bad = sample()
        bad["audits"].pop("largest-contentful-paint")
        result = audit.summarize(bad, "homepage")
        self.assertEqual(result["metrics"]["LCP"], "Not measured")


if __name__ == "__main__":
    unittest.main()
