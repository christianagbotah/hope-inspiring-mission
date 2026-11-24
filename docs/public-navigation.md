# Hope Inspiring Mission — grouped public navigation

The website header is deliberately compact. Pages remain at their existing
public URLs and in their existing Wagtail page tree; this change only groups
the header links into visitor-friendly parent/child disclosures.

| Top level | Children |
| --- | --- |
| Home | Direct homepage link |
| About | About Us, Team |
| Our Work | Projects, Causes, Impact |
| News & Events | News, Events, Gallery |
| Get Involved | Volunteer, Partner with Us |
| Contact | Direct contact link |
| Search | Direct site search link |
| Donate now | Persistent action button |

Only existing, **published and unrestricted** Wagtail site-root pages appear.
A missing, unpublished or password-/login-restricted child is not linked. A
group with no public children disappears; there are no broken placeholder links.

## Visitor and accessibility behavior

- Parents use native HTML `<details><summary>` disclosure controls.
  They expand by click, touch, Enter or Space, even if JavaScript is disabled.
- The open panel displays real, clickable child pages. Only one dropdown
  remains expanded at a time with JavaScript enabled.
- Click outside or press Escape to close a panel. On mobile, choosing a page
  also closes the hamburger menu. The mobile panel scrolls within the viewport.
- An exact page link has `aria-current="page"`. When browsing an article or
  another nested page, its ancestor link has `aria-current="location"`.
  The parent category gets visible active styling but **does not** claim
  `aria-current`, avoiding duplicate current-page announcements.
- Search and Donate are always visible within the desktop navigation and
  easily reachable on mobile. The same footer and original direct URLs
  remain available.

## Editor handover

The dropdown labels and the four groupings are intentionally defined in
`mission/context.py`. Their child labels come from Wagtail page titles,
except the short editorial label `Impact` used in the header.

Editors can still create, edit, preview, publish, unpublish, reorder or
restrict the actual pages in Wagtail. No page content, slug, redirects,
SEO canonical URLs, media or donation permissions change as part of this
header improvement.

If the organisation wants different group labels or membership later,
update `PUBLIC_NAV_GROUPS`, adjust the accessibility regression tests,
and follow the normal CI and guarded release procedure. Do not use
public navigation to link to internal Wagtail-only pages.
