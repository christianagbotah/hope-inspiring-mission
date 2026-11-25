# Hope Mission homepage query performance

This is a conservative ORM improvement, not a page cache. All published,
restricted and editor-preview content checks still run on every request,
so newly published or restricted pages are not hidden or exposed by stale
cached HTML.

## Production baseline

On 2026-11-25, a **read-only** Django test-client GET to the live
production homepage reported 98 SQL queries, including 8 involving
`home_homeheroslide` and 45 involving `wagtailimages`. The page rendered
HTTP 200 and 27.0 KiB of HTML. Repeated public HTTP checks saw homepage
TTFBs in the rough 0.4–0.8 second range, with some worse outliers. This
is a diagnostic snapshot, **not** a Core Web Vitals or UX score.

## Changed implementation

- Materialise the homepage hero slides once using
  `select_related("image")`. Reuse the same list for preload hints,
  slide markup, navigation dots, count and fallback images.
- Eager-load the `cover_image` and `content_type` relations on featured
  projects, campaigns, team and article teasers. Partner logos are also
  fetched with their row.
- The dynamic `.live().public()` query chain is unchanged, including the
  site-tree scope and authorisation restrictions. No cache or additional
  dependencies were introduced.
- The isolated `home.homepage_query_tests` suite requires a single
  hero-slide query, no N+1 image lookups on featured card data, and
  correct draft/restriction filtering. It also renders multiple hero
  slides with responsive art and slider controls.

## How to validate after deploy

Only after a green full quality gate and a guarded, backup-first release,
measure the homepage again with the same read-only query-count method:

```python
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

with CaptureQueriesContext(connection) as captured:
    response = Client(HTTP_HOST="www.hopeinspiringmission.org").get(
        "/", secure=True
    )
print(response.status_code, len(captured.captured_queries))
```

Run under the private production settings, but do not print SQL text,
credentials, private data, or visitor PII to public logs. SQL counts
vary with published content, warmed image renditions and process load,
so compare counts with the earlier baseline and monitor real timings
before claiming measurable user-perceived speedups. All static image
and SEO checks remain part of the guarded deployment.
