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
