# Public Wagtail page visibility and privacy regression

## Editorial boundary

A Wagtail page can be **published** and still be **restricted** by a
password, by login or by authorised groups. The public website must not
advertise such a page or expose its name through internal links or search
preselection, even if staff may still open it in the CMS.

This release aligns the rest of the public site with the section-listing and
search isolation that was implemented earlier. All listed public discovery
queries now use both `.live()` and `.public()`, followed by the current
site's tree path where relevant.

The boundary covers:

- homepage programme, campaign, team and news preview cards;
- public header navigation;
- event-question preselection on the ordinary Contact form;
- sponsorship campaign options and campaign-ID validation on the Partner form;
- public sponsorship briefs;
- outgoing campaign-specific donation redirects, which also remain blocked
  unless a receiving account and fundraising terms are explicitly approved;
- related impact-story cards and programme links from approved results;
- recoverable public contact, volunteer and partnership form errors;
- administrator outbound outreach cards, so staff do not inadvertently share
  private programme links.

Approved activity-level impact records can remain visible on the public
transparency page when separately approved for publication, but their links
to a programme are suppressed if that page is now restricted. No underlying
impact evidence is exposed.

## CMS editor handover

To make a page visible to everyone, first check its Wagtail publication
state **and** its Privacy setting. Removing a restriction is a client editorial
decision, not a side effect of deploying code. Publishing a page does not
automatically remove its privacy restriction.

Staff should confirm that a previously public event/campaign has not been
restricted before sharing its link or tagging a public enquiry with it.
The site must never generate a public fundraising link for a private page.

## Safety and release verification

This change adds automated isolated-database tests for public homepage
highlight lists, navigation, private event IDs, public sponsorship
selections, rejected partner submissions, sponsor briefs, donation routes,
outreach, impact programme links and private form-error fallback.

It does not publish private content, modify its permissions, send mail,
create donation approvals, introduce background tracking or alter real
beneficiary records.
