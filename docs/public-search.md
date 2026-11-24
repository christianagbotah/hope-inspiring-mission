# Hope Inspiring Mission — public site search

## Why it matters

The previous Wagtail starter search returned HTTP 200 but used a template
block that the public layout never rendered, leaving visitors with no visible
search interface. The underlying query also searched all live Wagtail pages
globally rather than only pages from the requested website.

This release provides a discoverable, modern search page at `/search/`,
linked from the header and footer. It helps visitors find existing published
programmes, stories, events, news and ways to get involved instead of relying
only on menu browsing.

## What visitors can expect

- Type 2–100 characters and select **Search**. Results contain linked page
  titles, an available summary, and the page type.
- Search only includes **published, unrestricted pages belonging to the
  current Wagtail Site**. It does not expose drafts, member-only pages,
  password-protected pages or pages from another site sharing the database.
- Results are paginated ten per page and include accessible previous/next
  links, a live result-count message and suggested section links.
- The form and result cards are responsive and keyboard accessible.
- Empty/short queries show helpful guidance; invalid page numbers are handled.
- The public search page and its queries are excluded from indexing,
  analytics, referrer transmission and shared HTTP caching.

## Editor handover

Editors manage searchable information through **Wagtail Pages**, not by
editing a separate search index. When an approved page is published, Wagtail's
configured database search backend can make the page title and indexed fields
discoverable. Keep page titles and search descriptions informative and factual.

Search does **not** grant a visitor permission to see unpublished or
restricted content. Do not place private contact data in public pages.
A visitor's query might still be recorded in ordinary infrastructure request
logs; never promise that no server-side request metadata exists.

## Verification

The isolated release gate tests rendering, current-site scoping, excluded
draft/restricted/foreign content, pagination, malformed input, escape safety,
header/footer discovery, noindex/no-referrer/no-store and absence of analytics.
Promotion follows GitHub PR review and the existing backup-first deployment
that confirms public release parity and runs smoke and SEO/media checks.
