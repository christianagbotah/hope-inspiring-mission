# Browser QA: mobile, desktop, accessibility and performance

The project already has a read-only daily audit for public HTTP, security
headers and SEO metadata. This **separate** Lighthouse workflow measures actual
rendered pages in a headless Chrome lab environment. It creates **no** contact,
volunteer, donor or newsletter submissions and never authenticates or follows
private CMS links.

## Coverage

The `Hope Mission browser accessibility and performance` GitHub Actions
workflow covers five public-page/device combinations:

- Home — mobile and desktop.
- Contact — mobile.
- Volunteer — mobile.
- Partnership — mobile.

It runs once weekly, on manual dispatch, and after changes to public
templates/static assets on `main`. The browser audit reads the **currently
deployed public website**, which may be older than the GitHub commit; check
release parity separately before interpreting a result as a particular source
revision. The job uses pinned Lighthouse and Chrome with no paid provider or
personal user accounts.

Download the seven-day workflow artifact `hope-mission-browser-qa` to review
full Lighthouse JSON, and read the GitHub job summary for:

- Mobile/desktop synthetic performance, accessibility, best practices and SEO
  category scores.
- Largest Contentful Paint (LCP), Cumulative Layout Shift (CLS) and Total
  Blocking Time (TBT) *lab metrics*.
- The top title-level failed diagnostics, without full HTML, DOM text,
  form field content, cookies or visitor identifiers in the text summary.
- Advisory targets only, not a synthetic 'pass certificate': accessibility,
  best practices and SEO 90; mobile performance 65.

The source-report interpreter is `scripts/summarize_lighthouse.py` and its
error handling / output privacy has offline regression tests in the regular
release quality gate. If Lighthouse fails to navigate or cannot produce a
complete JSON report, the workflow fails; it never substitutes zero scores
or fakes a successful audit. Scores below the advisory benchmarks are reported
as review items rather than silently hidden.

## How to act on findings

Prioritise inaccessible form labels or buttons, insufficient contrast,
broken focus navigation, headings, layout shift, oversized images, scripts
that block main-thread work and missing accessible names. Re-test mobile and
desktop after a code fix. Keep site content and visitor consent unchanged;
any production promotion must follow the guarded backup-first release
process.

**Important limits:** Lighthouse is a synthetic lab test and does not prove
real-user Core Web Vitals or WCAG conformance. Manual acceptance remains
mandatory: keyboard-only navigation, visible focus, screen reader on a real
device, 200–400% zoom/reflow, non-mouse form corrections, reduced-motion
settings, and actual consent-controlled enquiry workflow. Do not claim
complete accessibility or performance solely from a green workflow.


## First measured live-site baseline — 24 November 2026

The first GitHub-hosted Chrome audit ran successfully on the public site
([run 45303286291](https://github.com/christianagbotah/hope-inspiring-mission/actions/runs/45303286291))
and recorded these synthetic lab scores:

| Page / device | Performance | Accessibility | Best practices | SEO |
| --- | ---: | ---: | ---: | ---: |
| Home / mobile | 97 | 93 | 92 | 100 |
| Home / desktop | 100 | 93 | 92 | 100 |
| Contact / mobile | 99 | 96 | 92 | 100 |
| Volunteer / mobile | 99 | 96 | 92 | 100 |
| Partnership / mobile | 99 | 96 | 92 | 100 |

Lighthouse reported **zero layout shift and zero total blocking time** in
those runs, with home-mobile lab LCP at approximately 2.3 seconds.
These measurements do **not** reflect real-user field Core Web Vitals, and
the code checked by GitHub may be newer than the deployed public revision.

The retained short-lived Lighthouse JSON identified concrete accessibility
issues:

- Quick-action captions had approximately 4.22:1 contrast on white.
- Muted text in feature summaries and sidebars had approximately 4.38:1
  contrast on pale backgrounds.
- Breadcrumb text had approximately 3.61:1 contrast, and its links
  approximately 4.44:1, both below 4.5:1 for small text.
- The partnership legacy note had approximately 3.32:1 contrast on white.
- The homepage newsletter consent checkbox had a measured 13px × 13px
  target and insufficient separation from neighbouring form controls.

The targeted CSS update darkens only those muted text and breadcrumb colours
while preserving the mission brand. Its new 24px × 24px checkbox and label
spacing improve the newsletter touch target. Source-level contrast and sizing
tests are included in the CI gate, but **actual browser remeasurement must
wait until those CSS changes are deployed to the live site**. A green
source-code workflow cannot be substituted for the live Lighthouse rerun.

These findings concern only machine-testable checks; manual keyboard,
screen-reader, zoom/reflow and form reviews remain essential.
