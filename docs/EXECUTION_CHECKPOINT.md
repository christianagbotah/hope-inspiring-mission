# Hope Mission — execution checkpoint

**Last manually verified:** 2026-11-27 (UTC; refresh before use).

- **Production:** `https://www.hopeinspiringmission.org` served commit
  `30c780fc1c57f2c32b44981b1a4576f6a641a0a6` at the start of this
  work session. Three Hope services were active. Do not assume this has not
  been changed independently by another release or scheduled workflow.
- **Second open PR:** `feat/triage-return-context-20261127`,
  PR #41, reviewed source head `2fba19c2ccfb4247047ee9f011d7dfd792837199`.
  It preserves Lead Triage filter/page after owner actions with strictly
  validated return parameters and existing audit/permission constraints.
  Isolated `mission.lead_triage_tests`, `mission.lead_delegation_tests`,
  `mission.lead_ops_tests` passed **23/23** (November 27). GitHub Actions
  run `45976523475` failed before job startup with the same billing annotation.
  Not merged or deployed; no real enquiries were changed.
- **Current branch/PR:** `feat/event-discovery-schema-20261126`, PR #40.
  Feature/test code includes commit `cecabe62750939b5415465d553dd566ef0bbfe66`;
  resolve the latest branch head from GitHub before acting. Proposed event
  JSON-LD and authentic share-preview enhancements are NOT on production.
- **Local evidence:** isolated `mission.event_schema_tests`,
  `mission.event_interest_tests`, and `mission.ngo_schema_tests` passed
  **17/17**, following a fixture-only Unicode whitespace correction. No
  database migration is required. Repository branch pushed and clean.
- **Release blocker:** GitHub Actions PR #40 workflow runs `45898071496`
  and `45898193103` failed *before starting jobs* with the exact annotation:
  "The job was not started because recent account payments have failed or
  your spending limit needs to be increased." A job was retried without
  success. The blocked jobs have no executed test steps. This is NOT a
  failing full regression or a passing CI result. Do not merge/deploy until
  Actions is re-enabled and a reviewed run passes.
- **VPS caution:** shared root volume roughly 91% full. Do not create new
  duplicate checkouts or delete project files without recovery evidence.
- **Owner-controlled work:** real enquiry assignments, mailbox/domain
  authentication, MFA acceptance, approved fundraising, content claims,
  Search Console and analytics credentials remain pending authorised review.

## Next actions (in order)

1. Recheck `origin/main`, PR #40 and the exact live `/healthz/` revision.
2. Ask owner to resolve the private GitHub account's Actions billing or
   spending-limit block via `Settings > Billing & plans` (no billing changes
   without explicit consent); verify a *real executed* green gate for PR #40.
3. After CI passes, review/merge PR #40 using expected head SHA and release
   the resulting main commit through `scripts/deploy_production.sh` with its
   verified backup and public SEO/media/security checks.
4. After a real successful CI run, also review, merge and deploy PR #41\n   with the same backup and exact-revision checks. Keep separate PRs isolated.\n5. Record live evidence here; continue the next unblocked item in
   `docs/EXECUTION_BACKLOG.md`. Never change real financial, enquiry or
   email records simply to satisfy a readiness check.
