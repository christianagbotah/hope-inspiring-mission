# Hope Inspiring Mission — website productivity playbook

## What the website should measure

- **Donations received:** externally verified payments only, entered after the
  provider/bank record is reconciled. Separate USD and Ghana cedi (₵); no
  unsupported conversion or mixed-currency total.
- **Donation interest:** anonymous outbound PayPal/Cash App/campaign link clicks.
  These are NOT unique people, confirmed payments, or money received.
- **Qualified partnerships:** enquiries reviewed and deliberately marked as
  qualified by mission staff. They are not signed sponsorships.
- **Volunteer results:** applications, contacted candidates, actual placements.
  An application is not a completed volunteer engagement.
- **Audience growth:** requires connected Search Console and an approved
  privacy-conscious analytics tool. Existing analytics history is unavailable.
- **Impact:** only count beneficiaries, activities and programme results for
  which the mission keeps sufficient records and has publication consent.

## Operational routine

Every week:
1. Publish at least one authentic programme update with photos and verified
   achievements. Avoid identifying children without appropriate consent.
2. Review every Wagtail enquiry. Set the status to Contacted, Qualified,
   Follow-up due or Established as genuinely appropriate.
3. Choose one specific approved campaign to share via appropriate channels,
   and link to the relevant page instead of only the homepage.
4. Verify donation accounts and transaction references outside the website,
   then enter only reconciled gifts in the private snippet interface.
5. Confirm campaign-specific payment destinations with the organisation
   before making any dedicated CTA live.

Every month:
1. Visit the Wagtail Growth & Impact dashboard, export the monthly CSV report,
   and attach the payment-provider statements.
2. Reconcile payments, reversals/refunds, sponsorship enquiries, volunteer
   placements and confirmed programme achievements.
3. Calculate website return with clear denominators: verified funds and
   partnership value relative to website costs, while avoiding claims that
   website clicks necessarily caused a gift.
4. Identify a single campaign landing page or donation flow to improve next.

## Current constraints

- The three imported campaigns have no verified payment destination or funding
  goal; do not invent those data.
- No GA4/Search Console ownership or property identifiers have been supplied.
  The new site must not invent traffic or historic conversion statistics.
- PayPal/Cash App links go to the organization's configured provider pages.
  Outbound clicks cannot prove the provider completed a payment.
- Do not store full card details, bank account secrets, raw IP addresses,
  or unconsented donor details in website records.
- Campaign costs, screenshots of payment receipts, participant claims and
  sponsor commitments must be confirmed by the mission before publication.

## Release 1 acceptance — November 20, 2026

- The public Partner With Us page is live at /partner-with-us/.
- Visitor enquiries are captured privately with organisation and follow-up
  stage fields, using the existing CSRF, consent and rate limits.
- The PayPal and Cash App links are server-validated and anonymous click counts
  are recorded. The website never handles card data or claims that clicks
  represent money received.
- The Wagtail Growth & Impact dashboard is visible only to superusers under
  /admin/growth/; monthly privacy-safe CSV reports are available there.
- The Verified Gift snippet allows staff to reconcile external provider
  payment records; only verified and not-reversed gifts are counted as received.
- Campaign pages calculate confirmed totals from reconciled gift records rather
  than editable historical summary values. No unverified campaign amounts
  were automatically created or imported.
- 20 isolated automated tests passed, covering historical public forms,
  protected admin access, valid and invalid destination URLs, gift validation
  and newsletter privacy.
- The real partnership submission passed and its synthetic QA record was
  removed afterward. The audit smoke-click records were also cleared.
- A post-release database and media restore drill passed (39 pages, 115 images,
  3 hero slides and 21 redirects).
- Public SEO crawl passed: 35 pages, 12 image assets, one NGO schema, zero
  issues. The crawler excludes provider redirect endpoints to avoid creating
  synthetic donation-link clicks.
- Production is running Wagtail; the old WordPress content and snapshots
  remain available for rollback.

## Next value-producing integrations

1. Confirm a real fundraising target, budget and approved provider URL for
   each campaign; obtain organisational sign-off before adding amounts.
2. Connect Google Search Console and a consent-aware analytics system to
   establish organic search impressions, referrals and real conversion paths.
3. Assign an owner to acknowledge and qualify partnership requests within
   two working days; maintain follow-up stages and outcome evidence.
4. Publish genuine case studies and a verified impact report at least monthly.
5. Apply for Google Ad Grants only after checking the mission's eligibility,
   legal registration, website policies and campaign readiness.

## Release 2: campaign approval, follow-up and analytics preparation

The Wagtail Growth & Impact dashboard now lists every imported campaign with
the missing items needed before accepting campaign-specific online gifts:
- A positive, currency-specific funding goal approved by the organization
- A sufficiently detailed public campaign summary and relevant cover image
- A written description of the intended uses of the funds
- A verified PayPal or Cash App HTTPS giving URL
- Explicit final approval using the funding_approved editor checkbox

The campaign-specific giving link remains unavailable unless these conditions
are met. Existing imported campaigns default to *not approved*. Previously
published financial summaries are not automatically treated as reconciled cash.
Gift totals still come only from provider-reconciled, non-reversed records.

For partnership and volunteer enquiries, set assigned_to and follow_up_on
in the private Wagtail Enquiries snippet. The Growth & Impact dashboard shows
due and overdue open requests and excludes completed/closed enquiries from its
follow-up queue. No automatic messages are sent, and the monthly CSV labels
follow-up counts as a current workload rather than conversion results.

### Search Console and Analytics activation (client authorization needed)

1. An administrator should obtain the nonprofit's actual Google Search
   Console HTML meta verification token. Under Wagtail Settings > Site identity,
   choose the production website and paste ONLY that token into
   search_console_token. The public website then includes the verification
   meta tag in the HTML head. Staging never includes it. Verify ownership
   inside Google Search Console using the client's authorized account.
2. Create/identify an actual GA4 web data stream under the organization's
   authorized Google Analytics account. Before enabling, update the public
   privacy policy for analytics processing and retention as applicable.
3. Paste its real G-XXXXXXXXXX measurement ID in the Wagtail Site identity
   settings. The visitor's browser will not load Google Analytics until the
   visitor explicitly accepts in the on-page consent panel. Visitors may
   decline and reopen consent choices using Analytics preferences.
4. A blank GA4 field emits NO analytics loading code. Do not enter dummy IDs,
   insert hardcoded Google credentials or assume that past visitor counts
   can be recovered. Google Analytics only collects data from activation
   onward and remains subject to user consent and browser privacy choices.
5. Once verified, check real network requests, GA4 DebugView/Realtime (only
   with test consent), Search Console sitemap coverage, and appropriate
   retention/consent controls before relying on acquisition numbers.

This is a code-level connection point, NOT a claim that a Google Analytics
or Search Console property has been verified or connected already.

## Release 3 — evidence-backed programme impact reporting

### In Wagtail: review a real outcome

Open Snippets > Impact results, then choose Add an Impact result:

1. Link to the relevant programme, if one exists in Projects.
2. Enter a clear activity-level label, the actual quantity, measurement unit
   and the date the activity occurred. Example unit: 12 sessions, NOT
   12 unique people unless attendance records prove that interpretation.
3. Write a public summary without personal details or identifying children.
4. Keep supporting source information in the **private** evidence fields:
   source type, a unique internal document reference and where staff can find
   the actual register, receipt, partner confirmation or project report.
   Never upload personal beneficiary registers or card information into the
   public content fields.
5. Keep the status as Draft while the information is being reviewed.
6. An authorized mission reviewer should compare the record against the
   original evidence, enter their name, and explicitly set the record to
   Approved. The form enforces minimum documentation requirements.
7. The newly approved activity then appears on /impact/ and the private
   Growth & Impact dashboard. A withdrawn or corrected activity disappears
   from the public feed and no longer counts in the approved-results report.
8. A Wagtail public impact page has been created once under the homepage.
   It has an honest empty state until the mission approves actual records.

The monthly Growth CSV exports the **number of approved activity records**
in the selected month, not total or unique beneficiaries. Overlapping
participant counts must not be aggregated into a single sitewide headline
without a verified deduplication method.

The historical homepage numbers (100+ discipleship participants, 200+
pupils supported, 5 computers donated) remain labelled historical, separate
from the new review-controlled activity records. The organization should
confirm the documentary support for those historic figures before relying
on them in grant applications or sponsor proposals.

### Reporting outcomes

The impact module makes results reviewable and publishable; it does not
manufacture achievements. The client's staff must add the real source
documents and sign off facts. Combining this workflow with the existing
fundraising ledger, partnership pipeline, staff follow-ups and monthly CSV
lets management assemble a traceable impact report instead of relying on
page-view or click counts.

## Release 4 — Lead response accountability and staff digest (November 2026)

**Goal:** prevent partnership, volunteer and general website enquiries
from being forgotten after an automated website acknowledgement.

### Automatic targets for new public enquiries

- New partnership/sponsorship enquiries: next working day.
- New volunteer and general contact enquiries: within two working days.
- Targets count Monday to Friday only. They do not account for public
  holidays, and they are an internal scheduling goal rather than a promise.
- Every valid new enquiry is still saved before the mission's immediate
  private notification email is attempted; no automated outbound
  replies or follow-up messages go to visitors.
- Existing enquiries keep their current schedule and assignment unchanged.
- Editors can change staff ownership, the target date and the stage under
  Wagtail Snippets > Enquiries.

### Wagtail workflow

Under Growth & Impact, the follow-up section highlights:
- **new and unassigned** incoming requests, sorted oldest first;
- overdue and due-today open enquiries;
- unscheduled requests that need a staff decision.
- Links open the selected enquiry editor for direct assignment and follow-up.

When an enquiry is contacted, update its stage and use **contacted_at** and
the private staff notes for the actual communication. Do not mark a
volunteer application as an accomplished placement unless that actually
happened.

### Internal daily summary

A private systemd timer named
`lightworld-hope-wagtail-staff-digest.timer` runs every day at 14:00 UTC.
It reads the public production Wagtail settings and sends **at most one**
internal summary to the configured mission notification mailbox only when
there are new/unassigned, overdue, due-today or unscheduled open requests.

The email lists aggregate counts and a link to the protected Wagtail Growth
dashboard; it does not contain applicants' names, addresses or message
bodies. It is not a mailing list and does not contact applicants.

The delivery table prevents duplicate daily messages. If the SMTP server
rejects delivery, the command leaves the day eligible for retry.

To inspect without sending:

    cd /home/lightworld/webapps/hope-wagtail
    set -a
    source /home/lightworld/private/hope-wagtail/production.env
    source /home/lightworld/private/hope-wagtail/public-site.env
    set +a
    DJANGO_SETTINGS_MODULE=himsite.settings.production .venv/bin/python manage.py send_staff_digest

To disable the scheduled notifications without affecting the website:

    systemctl disable --now lightworld-hope-wagtail-staff-digest.timer

Notes:
- No current saved visitor enquiries were present when this release was
  prepared; the digest should not send until actual actionable requests
  arrive.
- The local server uses UTC for this daily schedule. Adjust the timer if
  the authorized mission mailbox needs another working-hours schedule.

## Release 5 — Outreach Toolkit and tagged enquiries (November 21, 2026)

This release equips Hope Inspiring Mission to distribute approved programme
content and measure the *enquiries submitted* from simple, tagged links,
without requiring a Google Analytics account or setting a tracking cookie.

### Staff workflow

1. Sign in to Wagtail and select **Outreach Toolkit**.
2. Pick the action: find a partner, recruit volunteers, or invite contact.
3. Choose a channel (WhatsApp, Facebook, LinkedIn, email or QR/print).
4. Copy the channel-specific public form link; share it with genuinely relevant
   people, partners and organizations. Do not mass-message strangers.
5. For individual programmes, use the suggested factual share text, which is
   taken from the current published Wagtail programme/page title and summary.
   No unverifiable achievement, fundraising target or donation promise is
   fabricated.
6. For a specific programme, use the "Track partnership interest" section to
   copy the matching tagged partnership enquiry form link.
7. After real enquiries arrive, open **Growth & Impact** and inspect
   "Enquiry source tags — last 30 days", follow-up dates, staff assignments and
   partnership stages. The monthly CSV also includes per-source enquiry counts.

### Interpreting the numbers responsibly

- Every form records only an **optional source tag and outreach campaign
  slug** supplied in its form URL. There is no device fingerprinting, visitor
  cookie or raw IP tracking for attribution.
- These tags are *unverified and user-editable*, so label resulting counts
  "tagged enquiries", **never verified conversions, traffic, unique people or
  guaranteed leads from that platform**.
- An "unattributed" enquiry had no supplied source label.
- A visitor may receive a tagged link and never submit the form; **there
  will be no record of that person or visit**.
- All existing safeguards remain: consent checkbox, CSRF, honeypot,
  rate limiting and staff-only enquiry details.
- The page share buttons use native outbound WhatsApp, LinkedIn and Facebook
  share endpoints only when the visitor actually clicks a button.
- Google Search Console/GA4 remain separately configurable, but no GA4 code
  loads on the public site without the organization adding its own real
  measurement ID and the visitor opting in.

### Distribution ideas for a mission employee

- Weekly: choose one real programme or impact story and create one approved
  social post, with a suitable photograph and a direct invitation to enquire.
- Monthly: ask at least one partner or supporter for permission to share a
  genuine success story; include a clear next action.
- After outreach: follow up with every incoming lead via the private Enquiry
  workflow, and mark outcomes only after they happen.
- Show the owner the monthly report: tagged enquiries, contacted and
  qualified partners, volunteer applications and externally verified gifts.

The toolkit does NOT post to social networks, send marketing campaigns or
generate fake followers. Those actions remain under the control of the
mission's authorized staff.

## Release 6 — Monthly client management and operating-cost reporting

The Wagtail Growth dashboard now links to a confidential,
print-friendly **Monthly Management Report**:

    https://www.hopeinspiringmission.org/admin/growth/report/

After signing in as a superuser:
1. Select the reporting month (future months cannot be requested).
2. Inspect the real activity recorded in the Wagtail database.
3. Click **Print / Save PDF** to print or save a PDF using the browser,
   then share only with the mission's authorized management.
4. Optionally use the existing monthly CSV export for raw, privacy-safe
   metric definitions and reconciliation.
5. Review the actionable follow-up list and assign any outstanding cases.

### Operating-cost record entry

Under Wagtail Snippets > Website expenses, staff can enter a real domain,
hosting, maintenance or outreach expense with its provider, currency,
invoice date and amount. Enter the actual original currency, not a guessed
conversion. New entries begin as *Draft*. Before marking an entry
*Verified*, check the actual invoice and add the private reference and
a note about where supporting evidence can be found. No real receipt
details were supplied or prepopulated by this development.

**Important measurement definitions:**
- Provider-verified gifts **may include money originating outside the
  website**. They must not be described as website-generated revenue.
- Expenses reflect only invoices entered and confirmed by staff.
  A report showing no verified expenses does not mean renewal is free.
- Gifts and costs are displayed in separate USD and ₵ columns.
  No currency conversion or misleading blended ROI is calculated.
- Enquiries are counted when the website receives the form. Referral
  labels are self-submitted, not proof of their actual acquisition channel.
- Giving-page clicks are not confirmed payments.
- A "partnership established" count uses the lead's **current** staff-set
  stage and should not be presented as a historical signing date.
- Approved impact records count documented activity records, never the
  total number of unique beneficiaries across programmes.
- Content publishing is based on Wagtail's initial publication date,
  so imported articles may be shown as newly published by the rebuilt site.
- November 2026 is a **partial baseline**; tracking began on November 20,
  2026 and cannot reconstruct outcomes that were never recorded.
- The management report has superuser-only access, private no-store
  responses, and contains aggregate counts without visitor names,
  addresses, message bodies or internal evidence notes.

The report supports client-retention discussions by distinguishing
documented value, staff activity and unmeasured opportunities, rather
than making unsupported claims about "profit from the website".

## Release 7 — Campaign-specific corporate sponsorship briefings

The three published donation causes now have responsible sponsorship discussion materials while financial details remain unverified. The mission can approach potential corporate, church, individual and in-kind sponsors about its programmes without inventing a budget or prematurely taking campaign-specific payments.

### New public sponsorship briefings

Each published CampaignPage has a printable page at /sponsor/campaign/<campaign-id>/.
The three original causes are currently numbered 21, 22, and 23.

The briefing uses the existing Wagtail campaign title, summary, cover image and the mission's official tree emblem. It includes general collaboration options and a link to a campaign-specific partnership enquiry.

- The briefing is not a signed proposal, invoice, proof of impact or financial pledge.
- Until a campaign is explicitly approved for online giving, no goal, amount or payment instructions appear in the public briefing.
- After authorized staff complete the budget and use-of-funds checks and approve giving, only the approved goal and programme-specific use of funds may appear.
- Staff can print the page or save a PDF with the browser's Print / Save PDF feature.
- Unpublished campaigns and pages outside the requested Wagtail website are not exposed.
- The briefing has a noindex header so search engines favor the canonical published campaign page rather than duplicating the same content.

### Campaign-linked sponsorship enquiry

Each public briefing opens /partner-with-us/ and preselects the corresponding published campaign. The prospect can change that selection or choose a general partnership. Only a valid published campaign is accepted by the server, and the selected campaign is stored with the private Enquiry record.

The Growth & Impact dashboard campaign table shows the number of partnership enquiries associated with each campaign. The monthly CSV includes aggregate campaign interest without names, emails or message bodies.

### How staff can use the feature

1. Review the three published campaigns in Wagtail and confirm all descriptions and images.
2. Open the Outreach Toolkit or Growth dashboard and preview each one-page sponsorship briefing.
3. Print or save it as a PDF to discuss with suitable corporate CSR officers and potential sponsors.
4. Share the specific briefing link. The recipient can click directly into the targeted partnership form.
5. Assign the incoming enquiry to a staff member, agree follow-up and record actual outcomes.
6. Before accepting campaign-specific funds, confirm budget, intended beneficiaries, use of funds and destination account with the authorized mission officer.
7. Record only externally reconciled payments as verified gifts.

This is outreach infrastructure, not a claim that any campaign budget has been approved or that any sponsorship revenue has been earned.

## Release 8 — Actionable editorial and search-readiness review

The private Growth & Impact dashboard now includes **Editorial and search
visibility opportunities**, a read-only review of published campaigns,
programmes, news, impact stories and events under the current Wagtail site.
Only authorised superusers can see the list.

- Count published editorial pages needing a **custom** search description,
  a summary of at least 50 characters, or a cover photograph.
- Display the twelve highest-priority pages with direct **Review page** links.
  Campaigns and core programmes take priority over secondary content.
- Show how many News pages have an *editorial date* in the last 90 days and
  how many events have a future scheduled start date. Imported historical
  posts are not misrepresented as new on the basis of migration date.
- Exclude drafts, unpublished pages and pages belonging to another Wagtail
  site root. No personal enquiry details appear here.
- Do not automatically rewrite titles, publish invented stories, change
  fundraiser approvals, or infer actual search traffic from metadata.

### Suggested weekly operating habit

1. Choose one page from the queue and improve its summary using genuine
   programme details and approved photographs, captions and consent.
2. Add a unique search description that accurately explains the page;
   a missing *custom* description is a writing opportunity, not a broken page.
3. Publish a news update when there is an authentic activity to report.
4. Confirm event schedules with mission leadership before announcing dates.
5. Compare actual enquiries and verified gifts in the management report,
   while awaiting any organisation-approved analytics credentials.

This work helps the mission keep the site useful and gives the client an
accountable editorial queue. It does not demonstrate improved rankings,
traffic, donations, or revenue without subsequent external evidence.

### Safe regression test command

Run with the explicitly isolated, in-memory test database rather than
using or dropping the shared PostgreSQL test database:

    DJANGO_SETTINGS_MODULE=himsite.settings.test .venv/bin/python manage.py test mission.tests mission.growth_tests mission.growth_followup_tests mission.impact_tests mission.lead_ops_tests mission.monthly_report_tests mission.outreach_tests mission.sponsor_brief_tests mission.editorial_health_tests --noinput

The test configuration accepts the historical QA hostnames for existing test
requests only. It is never used by the production systemd service.

## Release 9 — Editable official branding, archival editorial cleanup, private GitHub source

- The archived Hope Inspiring Mission tree emblem already exists in the Wagtail image library; it is the same 512×512 artwork as the static tree mark used in the original public header. Set it as both the editable **site logo** and **site favicon** under Wagtail Settings → Hope Inspiring Mission details. This is a reversible CMS setting; no new logo is invented.
- Header, footer, favicon, Apple touch icon and shortcut icon all read these CMS fields, while static assets remain fallbacks if an editor clears either field.
- `mission.brand_tests` checks consistent editable branding and fallback behaviour with temporary test media, without altering production assets.
- `manage.py refresh_archival_summaries` previews five source-grounded improvements to short summaries on an archived fundraising cause, three 2020 articles and a 2021 event listing. `--apply` publishes them only when the imported title, summary, search description and latest draft body match the expected original. Existing staff edits cause a hard stop; dates and fundraising approvals are never changed.
- Source repository: https://github.com/christianagbotah/hope-inspiring-mission — **private**. Keep the repo private and push only committed application source, never `var/`, production `.env` files, media, user records, backups, credentials or database dumps.
- The VPS runs only checked-out application code and its existing virtual environment; do not retain multiple release directory copies merely for rollback. GitHub provides source versioning; independently tested encrypted database/media backups remain essential and must not be uploaded to the code repository.

### Production handover still requires organisational inputs

1. The authorised NGO representative must supply the actual GA4 measurement ID and Search Console verification token; do not fabricate these or claim measured traffic.
2. Campaign-specific fundraising must remain unapproved until written budget, funding purpose and verified recipient/payment URL are entered and authorised; do not invent collected gifts.
3. Approved impact measures, programme photos with suitable consent, current news and scheduled future events must be supplied and published through Wagtail.
4. Independently verify delivery to the mission's intended inbox and that staff follow up on new enquiries and subscription requests.
5. Keep the public SEO audit, backups, monthly impact report, and disk-capacity checks in the operating routine.

### Safe verification

```sh
DJANGO_SETTINGS_MODULE=himsite.settings.test .venv/bin/python manage.py test \
    mission.tests mission.growth_tests mission.growth_followup_tests \
    mission.impact_tests mission.lead_ops_tests mission.monthly_report_tests \
    mission.outreach_tests mission.sponsor_brief_tests mission.editorial_health_tests \
    mission.brand_tests home.tests --noinput
DJANGO_SETTINGS_MODULE=himsite.settings.production .venv/bin/python manage.py check
DJANGO_SETTINGS_MODULE=himsite.settings.production .venv/bin/python manage.py refresh_archival_summaries
```

Only the explicitly requested `refresh_archival_summaries --apply` mutates archived content; all commands above are read-only or use isolated SQLite test data.

### Outbound email deliverability observation — 21 November 2026

One controlled live message was submitted by the configured SMTP transport to the authorised website administrator's Gmail inbox. SMTP accepted one message, and Gmail received it, but classified it as **Spam**. Gmail's message authentication results reported **SPF pass, DKIM pass and DMARC pass** for the current sender domain, `lightworldtech.com`. The current sender is `no-reply@lightworldtech.com`, which is not the organisation's own domain.

This demonstrates that SMTP connectivity and successful domain authentication **do not guarantee inbox placement**. Do not mark production newsletter/inquiry email deliverability as verified until a real recipient confirms receipt in the intended inbox. Leave the existing functioning outbound provider in place until the NGO authorises a branded sending address and its SPF, DKIM, DMARC and return-path configuration has been validated. Never alter domain DNS or spoof `@hopeinspiringmission.org` as the From address without mailbox/provider authorisation and authentication. Staff should check Spam while the sending reputation is being resolved. No subscriber data should be used for diagnostic bulk emails.

## Release 10 — Audited, staff-operated lead response desk

The private Wagtail **Growth & Impact** area now offers a quick, auditable follow-up workflow, addressing the gap between receiving an enquiry and taking meaningful action.

- Staff with existing superuser authorisation can select **Assign to me** on unassigned open enquiries. A second identical assignment does not create another audit entry.
- A small **Quick follow-up** expander on the due/overdue queue allows a responsible staff member to set a follow-up date from today to 180 days ahead.
- **Record contact** is available only after the staff member explicitly confirms that they *actually contacted* the person. It also requires a next-contact date. This changes the enquiry to `contacted`, assigns it to that staff member and records the real action time. It does not send an email.
- Assigned enquiries cannot be silently taken away from another staff account. Closed/established enquiries cannot be modified by these buttons.
- Every successful change creates a private `EnquiryStaffAction` event with the actor, type, previous/next follow-up dates and timestamp; it does **not** store the visitor's email, message, phone number or internal notes.
- The eight latest staff action events appear in the private dashboard. Existing Snippets → Enquiries editing remains available for full-record changes; the quick controls are a convenience, not a replacement.
- Only authorised superusers may call these CSRF-protected, POST-only endpoints. Validation rejects invalid and out-of-range dates. Responses do not expose visitor data, and changes never trigger automated external correspondence.
- This records staff activity, not an independently verified partnership outcome. Follow-up calls and emails must still be made by authorised people.

### Operational guide

1. Visit `/admin/growth/#follow-up-queue` and review overdue, due, unassigned and unscheduled counts.
2. Click **Assign to me** on an open request requiring action.
3. Open **Full details** to read the original enquiry and check the visitor's requested contact method and consent.
4. Contact the visitor using the organisation's authorised communication channel.
5. After *actually* contacting them, record the contact confirmation and set the next follow-up date; otherwise only change the date.
6. Check **Recent staff follow-up activity** and periodically reconcile claimed outcomes with genuine correspondence.
7. Because the current SMTP sender authenticated yet one controlled Gmail test landed in Spam, administrators must also review the Wagtail queue directly; do not rely solely on email notification delivery.

### Regression command

```sh
DJANGO_SETTINGS_MODULE=himsite.settings.test .venv/bin/python manage.py test \
    mission.response_desk_tests --noinput
```

The development suite uses an isolated SQLite test database, not production PostgreSQL. Deploy the code and run the new migration `mission.0012_add_enquiry_staff_action` before restarting the website services.

## Release 11 — Email-authentication readiness and complete lead triage

The read-only `manage.py audit_mission_mail_dns --json` command checks the organisation's and configured sender's public MX, SPF and DMARC records. It does not write any DNS records, send mail, or test an inbox. The Growth & Impact dashboard shows the configured sender domain and whether it matches the organisation's domain, with a correct distinction between a local mail handoff and external SMTP delivery.

### Verified production configuration, 22 November 2026

- Public website domain: `hopeinspiringmission.org`; email is currently sent as `no-reply@lightworldtech.com`.
- The Django application hands outbound mail to a server-local MTA over `127.0.0.1:25`. Lack of TLS on **this loopback hop** is not by itself evidence that server-to-server mail is unencrypted; that downstream transport requires a separate MTA audit.
- `hopeinspiringmission.org` has an MX record but no discoverable apex SPF record and no `_dmarc` policy at the time of the check. The existing `lightworldtech.com` sender does have SPF/DMARC policies, and Gmail's 21 November test reported SPF/DKIM/DMARC passes but placed one message in Spam.
- The DNS condition **does not justify changing the From address today**. The mission must first authorise a branded mailbox and its sending provider and publish the provider-approved SPF, DKIM and DMARC configuration. Adding guessed or duplicate SPF records can break delivery. The mission's domain TXT verification and its Google account ownership must be confirmed separately from Wagtail's optional HTML-token setting.
- The dashboard's mail readiness panel is **configuration-derived**, not a live inbox-delivery monitor. Keep reviewing the in-app enquiries regardless of email delivery.

### Complete private response queue

The Growth & Impact response desk now includes:

1. **Overdue / due today** requests, as before.
2. **Upcoming scheduled** requests after today (nearest first).
3. **Unscheduled** open requests, including those previously difficult to find without opening the Snippets register.

All three sections reuse the same CSRF-protected action component. Staff may claim unassigned requests and, once assigned, update their next-contact date or explicitly attest that actual contact occurred. Dates must be today to 180 days in the future. The backend continues enforcing permissions, avoiding duplicate records and auditing each change. Closed/established requests are excluded from all follow-up queues.

The dashboard previews at most 12 records per section; the full Enquiries snippet remains the complete register. Staff must not claim that a visitor was contacted solely because a date was scheduled.

### Tests

```sh
DJANGO_SETTINGS_MODULE=himsite.settings.test .venv/bin/python manage.py test \
  mission.mail_readiness_tests mission.response_desk_tests --noinput
```

Domain DNS observations can change. The CLI performs live read-only DNS checks and should be rerun after the authorised DNS/mailbox work; it is not a guarantee of inbox placement.

## Release 12 — Outreach response evidence for website-renewal reviews

The mission already provides tagged links through the Outreach Toolkit. The Growth & Impact dashboard and the monthly management report now show **which tagged campaigns led to actual form submissions**:

- Last 30 days on the private dashboard: campaign tag, total enquiries, partnership interest, volunteer interest, general enquiries and partnerships currently marked "established" by staff.
- The printable, monthly management report adds a campaign-response table and counts of submitted enquiries with or without campaign tags. It shows up to twelve of the most frequently submitted tags, with an "other tagged enquiries" count.
- The private monthly CSV export includes **every campaign tag recorded in that calendar month**, not only the top 12, with individual aggregated counts for each enquiry type.
- All numbers come from the existing `Enquiry` records. No new visitor-tracking cookies, hidden third-party scripts, duplicate databases or extra paid SaaS services are required.
- Campaign/source tags are supplied with the visitor's link/form, and may be copied or modified. They are **not verified acquisition** or unique visitors; partnership stages are entered by staff and are **not** independently validated outcomes. A website payment-page click remains distinct from externally confirmed gifts.
- The tables and CSV contain no visitor names, addresses, private messages or internal notes; only authorised superusers can open the associated routes. Monthly aggregation is based on enquiry reception time, while established-stage counts reflect **current status** when the report is generated.
- The report's six-column table scrolls horizontally on small screens and remains print-friendly. All historical data before 20 November 2026 remains explicitly marked as unavailable/partial.

### Suggested use

1. Share approved, genuine programme links from `/admin/outreach/` through real authorised channels.
2. Review `/admin/growth/` weekly for what **submitted an enquiry**, not mere social reach. Ask staff to follow up on every real enquiry.
3. Produce `/admin/growth/report/?month=YYYY-MM` at month-end and download the matching `/admin/growth/export.csv?month=YYYY-MM` when a full campaign-tag breakdown is required.
4. Record reviewed expenses, genuinely verified gifts and reviewed programme outcomes separately in Wagtail. Do not interpret tag counts as financial ROI or credit gifts to a campaign unless payment provenance is established independently.
5. In addition, obtain the mission's permission for an organisation-controlled Google Analytics and Search Console property to measure audience reach and search impressions; this system only counts explicitly submitted forms.

### Test command

```sh
DJANGO_SETTINGS_MODULE=himsite.settings.test .venv/bin/python manage.py test \
 mission.outreach_measurement_tests mission.monthly_report_tests mission.outreach_tests --noinput
```

## Release 13 — Campaign-to-partnership conversion fixes

An audit of the public website revealed an actionable gap: campaign-specific outreach links showed an interest form, but did not preserve the real CMS campaign ID; a visitor could submit an enquiry without the specific project being attached. Another gap was that approved fundraising campaigns displayed a payment button and a sponsor brief but lacked the same direct partnership-enquiry CTA available to unapproved campaigns.

This release closes those two gaps without weakening fundraising approval rules:

- The existing private Outreach Toolkit continues generating labelled referral URLs for WhatsApp, LinkedIn, Facebook, email and printed QR sharing. For a *published fundraising campaign*, its tagged partnership links now also carry `project=<published Wagtail campaign ID>`. General partnership and volunteer outreach links remain unrestricted to a single project.
- The published partnership form already supports an explicitly selected, site-scoped campaign; linked campaign IDs now pre-select the correct option. Staff can identify the genuinely selected campaign on a submitted `Enquiry` record. Both referral source and tag remain **unverified self-submitted values**, not proof of marketing attribution or a pledge.
- Every published campaign detail page now offers an explicit **Discuss a partnership for this project** action, irrespective of whether online giving is approved. It links to the relevant `project` and campaign tag and scrolls to the partnership form.
- The public sponsorship brief also points to that form anchor, retaining its selected campaign and permitted source code. These pages do not automatically approve campaign fundraising, solicit payment, or invent impact or funding figures.
- Existing form security, CSRF checks, anti-spam throttle, visitor consent, project site isolation, internal lead follow-up date and non-public enquiry storage remain intact.

### Practical verification

After deployment, visit `/admin/outreach/` and find a genuine published campaign. Copy its WhatsApp/QR/email *partnership referral link*. The visitor should see the matching campaign already selected in `/partner-with-us/`; a valid submitted enquiry should then appear in the secured CMS with both `interested_campaign` and the tagged outreach context.

An authorised staff member must still contact the person, agree on terms and record the follow-up separately. An enquiry is not a payment, binding sponsorship or measured return on investment.

## Release 14 — Enquiry email submission visibility

This release adds **private per-enquiry mail handoff status** to the website's existing durable submission process. The status is *not* a claim of inbox delivery. On a new submitted enquiry, the website records:

- `accepted`: Django's mail backend reported accepting exactly one message for the configured outbound SMTP service. A spam folder or subsequent relay rejection can still prevent actual inbox delivery.
- `failed`: the mail submission threw an exception or returned a count other than one. The stored enquiry and follow-up date remain intact.
- `disabled`: outbound notification was not attempted because delivery was disabled by configuration.
- `attempting`: submission began, but no completed outcome was stored (for example, a worker stopped before the request completed). This warrants a staff review, not an assumption of failure or success.
- `unknown`: records created before this field existed. The migration does **not** fabricate a historical mail-delivery result.

The private `/admin/growth/` dashboard now aggregates these statuses for enquiries received in the past 30 days and shows a limited, non-sensitive table linking directly to the relevant Wagtail enquiry edit view when acceptance was not recorded. It deliberately avoids storing SMTP exception strings, visitor message bodies, mail passwords or target addresses in these status fields. No automatic resending is enabled, and status controls cannot be edited manually through the Enquiry model.

**What still needs action:** The current SMTP sender is the existing Lightworld domain; a controlled administrator-to-Gmail test on 21 November 2026 authenticated successfully but landed in Spam. A read-only Exim audit on 22 November counted three server-wide mail items around four days old, with historical deferral, timeout and rejection diagnostics. That queue is shared across hosted apps and cannot be attributed to Hope Inspiring Mission from the count alone. Neither DNS nor queued items were modified by this release.

Review the Growth response desk daily even when notifications show accepted. Mission-owned mailboxes and provider-approved SPF/DKIM/DMARC must be established and independently tested before switching to a branded `@hopeinspiringmission.org` sender. The site currently has an MX record but lacks discoverable SPF and DMARC records for the mission domain; configuring those requires verified control and an authoritative sending-provider policy.

## Release 15 — Safer manual responses and more precise mail-DNS diagnostics

### Staff-facing manual response

In the superuser-only Growth & Impact response desk, an enquiry assigned to the signed-in owner has a **Draft email reply** link. The link opens a pre-addressed mail draft in the owner's default email application, with a neutral subject and friendly reply template appropriate to the enquiry type. It deliberately does **not** quote the visitor's private proposal, add CC/BCC addresses, promise dates, solicit payments, auto-send a message, change the enquiry stage, or create a misleading "contacted" event. The staff member must review/edit the draft, send it manually, and then use **Record contact** only after actual outreach.

The draft action appears only for an assigned owner on the private response desk, not public pages, unassigned enquiries or a different superuser. Invalid historical email strings are rejected rather than placed in a `mailto:` URL. Staff should still review the full private enquiry and confirm the requested form of contact; opening a draft is not evidence that the recipient was contacted.

### Mail DNS and handover audit

The existing read-only command, `manage.py audit_mission_mail_dns --json`, now also reports the parsed live mail exchanger names, whether each exchanger resolves via A/AAAA, counts of root SPF and domain DMARC policies, and warnings for **multiple** conflicting SPF/DMARC records. It correctly treats RFC 7505 `MX 0 .` as **no mail exchanger**. This command makes live DNS requests only when invoked by an operator, never during the public visitor or Wagtail admin page render, and does not modify DNS or send an email.

Read-only November 22, 2026 observations:
- Cloudflare nameservers: `desiree.ns.cloudflare.com` and `lennox.ns.cloudflare.com`.
- `hopeinspiringmission.org` MX: `10 mail.hopeinspiringmission.org.`; the exchanger's A record resolves to `163.245.212.15`.
- The VPS Exim listener exists on 25, 465 and 587. Generic `postmaster` routing returned a local virtual mailbox/delivery route. This is **not** proof that the mission has an authorised, tested recipient mailbox or that outside senders can reach the inbox.
- No apex `v=spf1` policy nor `_dmarc.hopeinspiringmission.org` policy was observed. This needs authoritative work with the NGO's Cloudflare zone and actual sending platform before changing the current `lightworldtech.com` sender. **Never paste a guessed SPF value or create more than one root SPF policy.** Validate DKIM signing and aligned Return-Path too; DKIM selector names cannot be inferred from mere DNS presence.
- The existing local Exim outbound service can accept a message without proving its external recipient received it. The previously verified Lightworld sender authenticated in a controlled 21 November test, yet landed in Gmail Spam; do not label it verified reliable.
- No unsolicited bulk tests, queue deletion/retry, DNS modifications or unapproved mailbox switch are part of this release.

### Operational acceptance

1. Obtain the organisation's authorised mailbox/provider choice and the DNS zone owner.
2. Verify the mailbox can **receive** from outside and staff can securely log in, separately from sending.
3. Publish the provider-appropriate **single** SPF, DKIM selectors and a reviewed DMARC policy; wait for DNS propagation; inspect the actual headers of a controlled test to confirm SPF, DKIM, DMARC alignment and human-observed inbox placement.
4. Only after passing those checks change `MAIL_FROM` / outbound settings using the secured production environment; avoid sending addresses/passwords through the public website or a GitHub commit.
5. Until then, check the private Growth response desk daily and use owner-only manual email drafts to ensure potential partners get genuine follow-up.

## Release 16 — Recoverable public enquiry validation

Contact, volunteer and partnership enquiries now return a **fully rendered, accessible Wagtail form with the visitor's existing entries intact** if server validation fails, rather than a plain-text error page that forces visitors to type everything again. This is especially important for detailed partnership proposals sent from a phone.

- Field-level error text is linked using `aria-describedby` and invalid inputs receive `aria-invalid=true` and a visible focus/border treatment. The form error summary has `role=alert` and an external, no-tracking helper script focuses and scrolls to it on error responses; there is no analytics collection from this script.
- The visitor's name, email, telephone, organisation, subject, proposal and consent checkbox state are preserved only within the **single no-store HTML error response**. No personal form data is put into the URL, cookie, Django session, mail log or analytics event. Django autoescaping prevents submitted HTML being interpreted as executable markup.
- For an invalid partnership enquiry, a valid published project choice and referral tags remain selected. A campaign belonging to a different Wagtail site cannot be selected, and tampered hidden source tags are discarded instead of echoed. There is no invented sponsor, verified donation or impact result.
- The error form returns HTTP 400 with `Cache-Control: private, no-store` and `X-Robots-Tag: noindex, nofollow`. A successfully corrected submission follows the pre-existing server-validated, CSRF-protected save-and-redirect path, with the normal thank-you response.
- Anti-spam throttling and the honeypot remain in place; rejected requests do not create enquiry records or send notifications. Invalid `kind` and honeypot submissions still receive a generic error for anti-abuse reasons, and rate-limited submissions still receive HTTP 429.
- Editors do not need to configure a new paid service or rebuild their content; normal Wagtail form page content is preserved.

### Smoke test

In a browser, open `/contact/`, `/volunteer/` or `/partner-with-us/`; enter a long sample enquiry with an invalid email or a missing required field (HTML5 built-in browser validation may catch common mistakes first). The server-side fallback should preserve the message, highlight the exact issue and not show a success notification. Correct the field, submit and confirm the public thank-you and corresponding private enquiry. Do **not** send arbitrary real test submissions to the public database during automated verification.

This release improves form recovery and conversion usability; it does **not** confirm the mail provider can reach every recipient's inbox. Keep reviewing the private staff response desk while sender DNS remains pending.

## Release 17 — Evidence-based staff first-response metrics

The private Growth & Impact dashboard now displays an enquiry receipt-cohort scorecard for the last 30 days, mirrored in the print-friendly monthly management report and monthly CSV export. These are *operational follow-through* measures for the mission's own website enquiries, **not** visitor traffic, unique donors, provider-confirmed message delivery or proven successful personal contact.

- **First contact recorded** means the earliest `EnquiryStaffAction(action="contacted")` was explicitly saved by an authorised staff member for that enquiry. Merely opening an email draft, sending an SMTP notification, marking a CRM stage as contacted, or populating the last-contact field does not count.
- **Without an audit after 48 elapsed hours** means the enquiry is at least 48 hours old, with no valid staff contact audit as of report generation. This is a prompt to check the response desk, not proof that no conversation happened.
- **Median hours to first recorded response** uses the earliest valid staff contact audit per enquiry, never the most recent call; omit the metric when there are no valid timings instead of inventing 0 hours.
- **Within 48 hours among matured enquiries** uses only enquiries at least 48 elapsed hours old as the denominator, preventing recently submitted enquiries from falsely depressing the percentage. Elapsed hours are distinct from the organisation's working-day scheduling targets.
- The 30-day dashboard and calendar-month reports count individual enquiry submissions, not deduplicated visitors. Monthly output is a *current-as-of-generated audit snapshot for enquiries received in the month*, not a historic immutable SLA record. Staff action audits can be added later. Dates and first-contact timestamps that are inconsistent (earlier than receipt or in the future) are not interpreted as a fast response.

No personal contact details, message bodies, subject texts, or tracking cookies are added to CSV metrics. The scorecard is private and only visible to authenticated superusers, as with all existing Growth reporting. No new mail or DNS changes are required and no fake enquiries are created in production.


## Keep public identity and search engine data consistent

The homepage NGO structured data now reads the same site-scoped Wagtail
`SiteIdentity` record used by the footer. An authorised editor can update the
organisation's email, phone, US/Ghana addresses, mission description and
social profiles in the CMS; there is no separate hardcoded search-schema
address to edit in code.

For accurate SEO:

1. Verify the official office/mailing addresses and legal organisational
   details with the nonprofit owner before editing.
2. Open Wagtail **Settings → Site identity** and update approved contact and
   profile fields. Leave a missing address blank rather than publishing an
   invented location.
3. Publish/save the approved setting, then inspect the public homepage's
   structured data and footer for agreement. Only HTTPS social profile URLs
   appear in the JSON-LD. The JSON-LD never includes donor payment links,
   individual beneficiary claims or internal enquiry data.
4. Keep search indexing and Search Console ownership separate from identity
   publication. An SEO validation passing does not prove a Google ranking,
   donation, audience or verified contact delivery.

The release gate includes tests for multi-site separation, changes made
through the CMS, and malicious markup within editable identity fields.


## Newsletter confirmation is an explicit consent action

Newsletter signups stay **inactive** after the signup form is sent.
The signed confirmation link expires after 48 hours and now opens a
private, no-cache confirmation page rather than activating the address
merely because somebody (or a mail-security scanner) visited the link.
The subscriber must select **Yes, confirm my subscription**, which
submits a CSRF-protected POST. Unsubscribe likewise requires a positive
form confirmation, so link-prefetching cannot opt someone out.

The confirmation and unsubscribe pages do not include the signed URL
in public canonical/OG metadata, do not load optional analytics, and
send `Referrer-Policy: no-referrer`. They do not display the email
address, and have `noindex` and `no-store` headers. Invalid, expired
and unknown-subscriber links cannot activate a record.

These software controls do **not** certify the outbound SMTP or DNS
sender. Do not enable newsletters until the nonprofit authorises the
sender, email authentication and actual inbox-receipt verification.


## Giving account ownership and public activation

Public donation routes are **off by default**, even if an old
WordPress-imported PayPal, Cash App or Zelle address remains visible in
the private Wagtail setting. A legitimate payment-provider domain only
proves a destination's technical URL format, **not** that it belongs to
Hope Inspiring Mission.

Only an authorised mission treasurer or owner should confirm current
receiving-account ownership, beneficiary/settlement details, refund and
receipt procedures and the exact payment destination. In Wagtail
**Settings → Site identity → External donation channels**, staff can
then enable the specific `PayPal approved`, `Cash App approved` or
`Zelle approved` control after those independent checks.

- Unapproved PayPal/Cash App endpoints return HTTP 503 without
  redirecting visitors or incrementing donation-intent counters.
- The donation page keeps contact-based giving instructions visible,
  but hides PayPal/Cash App links and the Zelle recipient while
  each is unverified.
- Changing an approved destination through the CMS requires staff to
  disable the approval, save the new destination, verify ownership,
  and then deliberately reapprove it.
- Campaign-specific funding still requires its own `funding_approved`
  decision, goal, purpose, beneficiary summary and verified destination.
- Anonymous clicks remain only interest signals, not confirmed gifts.
  Actual reconciled provider transactions remain the only basis for
  published fundraising totals.

Deployment of the safe default requires a reviewed schema migration.
This is a **fail-closed launch safety change**: existing public giving
links can become unavailable until the nonprofit supplies account
approval. Schedule acceptance and notify the authorised organisation
before any production rollout; never silently assume old accounts
are verified or switch flags to True automatically.


## Owner operational handover in Wagtail (25 November 2026)

The private **Growth & Impact** screen at `/admin/growth/` now begins
with a clear **Production handover — owner action checklist**. It is visible
only to authenticated superusers and carries `Cache-Control: private,
no-store` and `X-Robots-Tag: noindex, nofollow`. It displays aggregate
numbers only. It cannot send an email, change a fundraiser, enable MFA,
approve payments, or expose OTP secrets.

The checklist links to authenticator enrollment, email-readiness guidance,
Wagtail site identity/payment approvals, the genuine enquiry response desk
and editorial review. Status text is deliberately conservative:

- An installed or enabled MFA package is **not proof** of owner enrollment,
  fresh-login verification or lost-device recovery.
- A configured SMTP sender is **not proof** of DNS authentication or inbox
  receipt. The organisational domain and outgoing sender may differ.
- A valid hosted payment URL is **not proof** of verified recipient ownership,
  settlement, refunds or real donations.
- A Wagtail account and preview controls are **not proof** that the
  organisation's editor has personally completed acceptance testing.
- Stored leads and recorded contact actions represent real database records,
  not confirmation that every person has received a response.

Use this panel when the mission owner signs off each operational item; never
mark final sign-off automatically because automated tests pass. The
`mission.production_handover_tests` suite safeguards these distinctions.


## Editorial content-improvement queue

The private `/admin/editorial/` **Editable pages** section supports a
**Needs attention** filter, showing only *published editorial page types*
which the logged-in user may edit in the current Wagtail Site and which
may benefit from a custom search description, a summary of at least 50
characters or a suitable cover photo. It uses the same suggestions as the
owner-only Growth dashboard, but never discloses pages an editor cannot
change. The list is ordered by editorial priority for a practical work queue.
Selecting **Edit** opens Wagtail's normal editor; no text, images, factual
claims or publication states are changed automatically. These recommendations
are not claims about search ranking, indexing or image licensing.

## Public homepage event discovery

When the current website has a published, unrestricted Events section, the
homepage shows up to three published, unrestricted **future-dated** events in
chronological order. It reuses the existing event card and links to the live
event detail pages; visitor attendance is not claimed or auto-registered. If
no future-dated events are published, it invites visitors to the real Events
section without inventing events or dates. Draft, restricted, expired, and
other-site event records are not promoted. Publishers can edit event records
in Wagtail's Editorial Workspace; public changes still require the usual
editorial approval and publication steps.

## Event discovery in search and social previews

A published, unrestricted event's detail page can emit `Event` JSON-LD when
its real start date is still ahead and a venue name is populated in the CMS.
The schema includes only the title, canonical URL, start date and approved
venue name, plus a real description/cover image when available. It omits
unknown end times, tickets, event status, organiser, attendance mode and
booking promises, and it never infers these from a registration link. If the
start date is missing/expired, the venue is blank, or the page is restricted
or outside the requested Wagtail site, no Event schema is emitted. An event
with no physical address may not qualify for Google's event rich results;
structured data is not a guarantee of indexing or search placement. Editors
should verify dates, venue details, image rights and any external registration
link before publishing. Event social previews favour the actual published
summary instead of an unrelated generic organisation description. No event
records or real registrations are changed as part of this feature.
