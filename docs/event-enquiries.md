# Hope Mission event enquiries — staff and editor handover

## Public journey

A published Events page now offers **Ask about this event** whenever its
registration details are absent. The event page never labels the enquiry
as a ticket, registration or reserved place. Where editors enter an external
registration URL, the public page keeps both the external registration
link and the separate event-question link. Events can also be shared using
the existing WhatsApp, LinkedIn and Facebook sharing links.

The event-question link opens the mission's ordinary, CSRF-protected
Contact form. Only a published EventPage belonging to the current Wagtail
site can prefill a subject such as "Question about event: Event name" and
a descriptive outreach tag such as "event-event-slug".

The visitor must still provide a name, email, message and contact consent.
The ordinary enquiry handler stores the lead for staff follow-up. The tag
is *user-supplied attribution*, not proof that an attendee registered,
attended, paid, or followed an authenticated referral.

Malformed IDs, unpublished events and events from a different Wagtail
site do not prefill or disclose titles on the contact page.

## How editors use it

1. In Wagtail, open **Pages → Events → [event] → Edit**.
2. Confirm the event heading, summary, appropriate start date and venue.
   Leave unverified historical dates blank rather than inventing dates.
3. Add an external registration link only when the mission has confirmed
   the provider and destination; it remains an independent website.
4. Save a draft, preview and publish using the normal Wagtail workflow.
5. On the published event page, choose **Ask about this event** to confirm
   the visible prefilled subject. Do not submit a fabricated production
   enquiry merely to test an automated conversion number.

An authorised case handler then reviews contact enquiries in Wagtail,
checks the subject and outreach tag, and responds through the established
staff follow-up process. The enquiry is not a signup confirmation.
No new email, SMS, payment processor, event attendance tracking or
automated confirmation message is enabled by this release.

## Verification

The isolated release gate tests the visitor journey, source tag,
CSRF-protected consent submission, site isolation, unpublished-content
privacy, invalid IDs and the external-registration fallback. Deployment
uses the existing backup-first guarded release and live SEO/media audit.

## Public Events and section listing behaviour

The public Events page divides records **only when dates are published**:
- **Scheduled events:** start date is today or later, ordered by nearest date.
- **Earlier events:** dated records before today, ordered newest first.
- **Events without published dates:** undated records, including historical
  imports such as those whose date cannot be verified.

An undated event is never described as an upcoming event, a confirmed
upcoming schedule, or a registration opportunity. The page's event cards
print an accurate published date or **Date not published**; editors should
verify historical material before filling missing dates. There is no invented
attendance or impact history.

All public section listings (projects, news, team, galleries, campaigns and
events) now show **12 cards per page** with keyboard-accessible next/previous
page navigation. Drafts and password/login-restricted pages do not appear in
public index listings, even when they share a published parent. News retains
reverse editorial publication-date ordering. Invalid page numbers fall back
to a valid page.

Editors still publish via their existing Wagtail roles and permissions.
These changes do not create event registrations, new donation destinations,
additional forms, or automatic notifications.
