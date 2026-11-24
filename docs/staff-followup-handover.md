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
