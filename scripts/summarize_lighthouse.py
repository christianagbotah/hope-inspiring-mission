#!/usr/bin/env python3
"""Summarise read-only Lighthouse browser audits without overstating compliance.

This script reads public-page Lighthouse JSON files. It does not run Chrome,
make network requests, access secrets or persist any visitor information.
"""
import argparse
import json
import os
from pathlib import Path

CATEGORIES = (
    ("performance", "Performance"),
    ("accessibility", "Accessibility"),
    ("best-practices", "Best practices"),
    ("seo", "SEO"),
)
ADVISORY_TARGETS = {
    "performance": 65,      # Mobile synthetic lab benchmark; not Core Web Vitals.
    "accessibility": 90,    # Not a WCAG certification.
    "best-practices": 90,
    "seo": 90,
}
METRIC_IDS = (
    ("largest-contentful-paint", "LCP"),
    ("cumulative-layout-shift", "CLS"),
    ("total-blocking-time", "TBT"),
)


class ReportError(ValueError):
    """Lighthouse report is missing critical data or its navigation failed."""


def summarize(report, name):
    if not isinstance(report, dict):
        raise ReportError(f"{name}: invalid report JSON")
    runtime_error = report.get("runtimeError") or {}
    if runtime_error:
        raise ReportError(f"{name}: Lighthouse navigation or runtime error")

    categories = report.get("categories") or {}
    audits = report.get("audits") or {}
    scores = {}
    for key, label in CATEGORIES:
        category = categories.get(key)
        score = category.get("score") if isinstance(category, dict) else None
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 1:
            raise ReportError(f"{name}: missing/invalid {label} category score")
        scores[key] = int(round(score * 100))

    metrics = {}
    for key, label in METRIC_IDS:
        audit = audits.get(key, {})
        value = audit.get("displayValue") if isinstance(audit, dict) else None
        metrics[label] = str(value)[:70] if value is not None else "Not measured"

    # Audit titles are generic diagnostic labels only. Never export page text,
    # DOM selectors, screenshots, cookies, headers, links or private form fields.
    findings = {}
    for key in ("accessibility", "seo", "performance"):
        refs = categories[key].get("auditRefs", [])
        ranked = []
        for ref in refs:
            item = audits.get(ref.get("id"), {})
            if not isinstance(item, dict):
                continue
            score = item.get("score")
            weight = ref.get("weight", 0) or 0
            if item.get("scoreDisplayMode") in ("manual", "notApplicable", "informative"):
                continue
            if score is None or score >= 0.9 or weight <= 0:
                continue
            ranked.append((float(weight) * (1.0 - float(score)), str(item.get("title") or ref["id"])[:110]))
        ranked.sort(reverse=True)
        findings[key] = [title for _, title in ranked[:4]]

    return {
        "page": name,
        "url": report.get("finalUrl", ""),
        "scores": scores,
        "metrics": metrics,
        "targets_for_review": [
            key for key, value in scores.items() if value < ADVISORY_TARGETS[key]
        ],
        "top_diagnostics": findings,
    }


def render_markdown(results):
    lines = [
        "### Hope Mission — synthetic browser audit",
        "",
        "Read-only Chrome Lighthouse runs against public pages. **These are lab scores, not real-user Core Web Vitals, comprehensive WCAG conformance or production acceptance.**",
        "",
        "| Page | Performance | Accessibility | Best practices | SEO | LCP | CLS | TBT |",
        "| --- | ---: | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for result in results:
        s = result["scores"]
        m = result["metrics"]
        lines.append(
            f'| {result["page"]} | {s["performance"]} | {s["accessibility"]} | '
            f'{s["best-practices"]} | {s["seo"]} | {m["LCP"]} | {m["CLS"]} | {m["TBT"]} |'
        )
    lines.extend([
        "",
        "Advisory targets for follow-up only: accessibility/SEO/best practices 90, mobile performance 65. A score above a target does **not** establish compliance or good real-user performance.",
        "",
    ])
    for result in results:
        if result["targets_for_review"]:
            lines.append(
                "**Review " + result["page"] + ":** " +
                ", ".join(result["targets_for_review"]) + " below advisory targets."
            )
        for area, issues in result["top_diagnostics"].items():
            if issues:
                lines.append(
                    "- " + result["page"] + " " + area + " diagnostics: " +
                    "; ".join(issues)
                )
    lines.extend([
        "",
        "Still required: real-device keyboard and screen-reader review, 200–400% zoom/reflow, manual form submission with consent, Search Console data and genuine Core Web Vitals from actual visitors.",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", help="Lighthouse JSON reports")
    parser.add_argument("--out", default="var/qa/lighthouse-summary.json")
    args = parser.parse_args()
    summaries = []
    try:
        for filename in args.reports:
            path = Path(filename)
            report = json.loads(path.read_text(encoding="utf-8"))
            summaries.append(summarize(report, path.stem.replace("_", " ")))
    except (OSError, json.JSONDecodeError, ReportError) as exc:
        parser.exit(1, f"Lighthouse report invalid: {exc}\n")
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({
        "disclaimer": "Synthetic browser audit, not a WCAG certification or real-user Core Web Vitals.",
        "results": summaries,
    }, indent=2), encoding="utf-8")
    markdown = render_markdown(summaries)
    print(markdown)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(markdown + "\n")
    print("BROWSER_AUDIT_SUMMARY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
