# Hope Mission — least-privilege enquiry follow-up desk

The organisation can delegate real contact/volunteer/partnership follow-up
**without** giving every staff member the superuser Growth & Impact dashboard,
donation reconciliation or access to all visitors' private enquiries.

## What the new desk does

Under `/admin/my-followups/`, a specifically authorised Wagtail staff
member sees **all open enquiries assigned directly to that account**, displayed 25 per page,
including their consented contact details, request text, previous contact
date and next action date. Their view includes counts for overdue, due-today,
unscheduled and all assigned open enquiries.

The desk includes privacy-safe filters for **all**, **overdue**, **due today**, **upcoming**, and **unscheduled** work, plus accessible previous/next page links. The compact-screen layout stacks each enquiry into an individually labelled card rather than requiring a very wide table. Filter and page are retained after saving; incoming filter and page values are validated and never used as redirect URLs. An enquiry belonging to another handler cannot appear through any filter or page.\n\nStaff can schedule a follow-up or attest that they **actually contacted**
the enquirer, with a CSRF-protected form and a follow-up date from today to
180 days ahead. Changes create a private `EnquiryStaffAction` audit event
recording actor, action and previous/new date, without copying message text
or private email addresses into the audit record.

This page never sends any email/SMS, auto-claims cases, publishes donor
information, or verifies a partnership as established. Cases marked
`won` or `closed` are excluded. A guessed enquiry ID belonging to
another staff member returns 404 without modifying any record.

## Authorised role setup (must be approved by nonprofit owner)

1. An existing authorised Wagtail superuser creates a **separate named
   staff account**, not a shared password, and applies any available MFA.
2. In Wagtail Groups / permissions, give the designated handler:
   - `wagtailadmin.access_admin` (access to Wagtail administration); and
   - `mission.handle_assigned_enquiries` (the dedicated permission created
     by migration 0015).
3. Do **not** grant `is_superuser`, finance/gift permissions, `mission.view_enquiry`,
   `mission.change_enquiry`, or access to unrelated page collections unless
   independently justified by the person's job.
4. Through the authorised enquiry administration interface, the administrator
   assigns each legitimate enquiry to the responsible named handler.
   **No existing enquiry is assigned automatically by this release.**
5. The handler opens **My Follow-ups** in the CMS navigation and works only
   on assigned cases. When contact genuinely occurs, the handler ticks the
   attestation box and records the next follow-up date.
6. The owner reviews audit events, actual response times, overdue assignments
   and final outcomes in the protected Growth & Impact dashboard.

Removing the dedicated permission immediately denies the staff desk.
Reassigning a case to another user immediately removes it from the previous
handler's list and update permission. Passwords and personal enquiry data
must never be exported to public issues or GitHub logs.

## Release / acceptance

Migration 0015 registers one new Django permission but grants it to nobody.
Deploy only to the canonical authorised VPS checkout following the
backup-first release procedure. Confirm a staff test account sees **only**
its assigned test case, cannot open a different handler's case, and can
save a follow-up after explicit consent. Verify Growth & Impact remains
superuser-only. Do not create fabricated real production enquiries simply
to test.

The dedicated desk does not replace the full Wagtail enquiry snippet
for an authorised administrator, and its list is deliberately limited to
the first 100 assigned open enquiries. Role approval, MFA and human
end-to-end acceptance remain mandatory.


## Integrated no-production-data acceptance regression

`mission/end_to_end_acceptance_tests.py` now exercises the actual system
components together against an **isolated Django test database**:

1. A visitor opens the contact, volunteer and partnership forms with CSRF
   protection, then submits one synthetic request through each real endpoint.
2. Durable `Enquiry` records receive the correct kind, follow-up date and
   email handoff state. The real SMTP sender is patched at the call boundary:
   no external connection is opened and no message is sent. Mock-accepted
   notifications omit private submitted names, addresses and text.
3. An unauthenticated visitor and a non-superuser handler cannot enter the
   private Growth & Impact dashboard.
4. A superuser claims a synthetic case, producing a private audit entry.
   Attempting to mark contact complete without an explicit attestation fails.
5. A role-scoped handler sees only the synthetic enquiry assigned to that
   account, schedules a next action with CSRF, and cannot act on a guessed
   ID for somebody else's case.
6. The monthly management CSV includes aggregated enquiry counts but not
   the synthetic visitors' names, emails or message text. No verified gifts
   are fabricated.
7. A draft Wagtail page is not public or linked in a custom header menu.
   The superuser can open it in the editor, publish a real Wagtail revision,
   then see it publicly. Applying a login restriction hides it again.

**The integrated regression must never run against production settings.**
Use the locked virtual environment with
`DJANGO_SETTINGS_MODULE=himsite.settings.test` and
`python manage.py test mission.end_to_end_acceptance_tests --noinput`.
It runs automatically in `scripts/verify_release.sh` before promotion.

This automated proof reduces integration risk but is **not a substitute for
human acceptance**. An owner must still log in on the real site, review the
two existing unassigned genuine enquiries, approve named handler accounts,
confirm an actual contact, verify mailbox delivery, preview/publish owned
content and confirm genuine giving destinations. Never mark an invented
visitor or test email as a real success.

## Owner-only Lead Triage screen

Open `/admin/lead-triage/` (or Wagtail's **Lead Triage** sidebar item)
to review **Unassigned**, **Overdue**, **Due today**, **Upcoming**,
**Unscheduled**, or **All open** enquiries. The default view prioritises
unassigned requests. Results are limited to 25 per page and include a link
to the original private enquiry. Closed/established requests are excluded.

Only authenticated active superusers can read this private, no-store screen.
The **Assign to me** control uses the existing audited, CSRF-protected
follow-up endpoint and returns to the unassigned queue. For assignment to
a different team member, open **Full details** and use Wagtail's staff chooser.
All other scheduling and contact-attestation safeguards remain unchanged.
The triage dashboard does **not** send email/SMS or certify contact occurred.
The existing `Growth & Impact` page links prominently to this screen when
open requests need attention.

### Delegating an enquiry to a colleague

The owner-only **Lead Triage** page lists only active staff with the
`mission.handle_assigned_enquiries` and Wagtail `access_admin` permissions
(or other superusers). Under
a currently unassigned request, expand **Assign another staff member**,
choose a colleague and tick explicit confirmation. The server validates
the target and locks the enquiry, refuses already-assigned and closed
requests, and records the actor and the delegated assignee in the private
`EnquiryStaffAction` audit. The recipient can see the record in their
**My Follow-ups** desk only if their access permission remains active.
There is no automatic message, email, SMS, reallocation of assigned leads,
or claim that the colleague has contacted the visitor. Only authorised
admins can assign. Enabling staff access is a separate owner-controlled step.

### Staying in your triage queue

The private Lead Triage page remembers the selected tab (Unassigned, Overdue,
Due today, Upcoming, Unscheduled or All open) and page number after an
owner records an assignment, schedule or actual contact. Delegation behaves
the same way. If the action changes which records match that filter, the
resulting list may have fewer rows or automatically show the last remaining
page. The return context is strictly validated against the known filters
and positive page numbers; other URLs are never accepted. The Growth & Impact
follow-up form continues returning to its existing Growth dashboard. No
message is sent and no contact is inferred by this navigation improvement.
