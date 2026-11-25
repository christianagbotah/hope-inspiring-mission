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

## Desktop mouse-hover behavior

On desktop with a mouse or trackpad, move the pointer over **About**,
**Our Work**, **News & Events**, or **Get Involved** to open the dropdown.
Moving to a sibling group switches menus, and moving outside a menu closes it.
The header links have modestly increased breathing room at desktop sizes
without reducing available width for Search or Donate.

Touchscreens and mobile layouts retain tap-to-open behavior. Keyboard users
can continue to press Enter or Space on a parent summary, navigate links,
and press Escape to close the menu.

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

## Change menus graphically in Wagtail

Authorised owners can select **Editorial Workspace → Edit website navigation**
or open **Settings → Public navigation** at
`/admin/settings/mission/publicnavigationsettings/` and manage the header
without modifying code or moving any actual pages. The new setting is
site-specific, so changing it does not affect an unrelated Wagtail site.

1. Leave the menu blank to use the existing four-group reviewed default.
2. To customise, add a **Dropdown group**, give it a short parent label and
   use **Choose a page** to add up to seven child links.
3. Drag groups and links into the order visitors should see them. Use no more
   than four groups so the header remains readable on medium-width screens.
4. Save and open the public website to check desktop and mobile navigation,
   keyboard controls, active-page highlighting and link destinations.

The direct **Home**, **Contact**, **Search** and **Donate now** links remain.
If an editor selects a draft, password-protected, login-restricted,
different-site or nested child page, that page is silently omitted from
public navigation; it never becomes public just because it was chosen in
the menu editor. Duplicate pages are also displayed only once. A parent
with no public children is hidden.

Do not create a menu that contains only private or invalid entries; it can
cause categories to disappear until publication/access is corrected. A
blank (unconfigured) menu safely restores the default groups.

`PUBLIC_NAV_GROUPS` in `mission/context.py` remains the fallback, not the
owner's required workflow. Do not change page slugs, the Wagtail page tree,
donation approval flags or privacy restrictions merely to rename a menu.

## Create new programme content without navigating the page tree

The **Editorial Workspace** has permission-aware shortcuts for News, Events,
Projects & Programmes, Campaigns, Team profiles, Galleries and Impact stories.
Each shortcut targets the section's appropriate Wagtail page type. An editor
without permission to add pages under a given section never receives a link
for that section. The normal Wagtail editor handles drafts, preview, review
and publishing; clicking a shortcut never publishes anything itself.

The page directory also has an optional status filter for Published, Draft,
or Unpublished edits, alongside the existing title search. All filters run
only after the site's page permissions are checked.
