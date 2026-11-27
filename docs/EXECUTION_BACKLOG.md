# Hope Inspiring Mission — Continuous execution backlog

This is the durable, repository-backed development queue for the Wagtail
nonprofit website. **Read `docs/EXECUTION_CHECKPOINT.md` first**, then inspect
GitHub `main`, open PRs, Actions results, and the exact live `/healthz/`
revision. Never assume this document's historic status is current.

## Mandatory workflow for every feature

1. Reconcile repository `main`, open PRs, CI results and live production revision.
2. Work only in the canonical private repository, with an isolated branch and
   no copies of dependencies or build trees on the shared VPS.
3. Implement one complete vertical slice; include permissions, privacy, failure
   cases, mobile layout, accessibility, tests, and updated owner instructions.
4. Run isolated tests, review sensitive changes, open PR and require GitHub
   quality gate success. Do not merge, deploy or mislabel CI as green if jobs
   were blocked before execution.
5. Use `scripts/deploy_production.sh --plan`, a clean matching `origin/main`,
   and then its SHA-locked `--apply` backed by a verified recovery snapshot.
6. Verify `/healthz/` exact commit, public routes, site-wide SEO/media audit,
   staff-only route protection, clean Git state, services and disk health.
   Record the result and the next action in the execution checkpoint.

## Priorities and acceptance evidence

### P0 — Security, release infrastructure and owner acceptance

- [ ] **GATE-01 Restore GitHub Actions execution.** GitHub job annotations on
  PR #40 state that the job was not started because recent account payments
  failed or the Actions spending limit needs adjustment. **Owner action:**
  review GitHub `Settings > Billing & plans`; do not change billing, plan,
  repository visibility or spending limits without explicit authorization.
  **Acceptance:** a real, successful quality-gate run with executed steps for
  the reviewed head commit. Retrying a job without resolving the billing
  restriction is not a passing check. PR #41 is blocked by the same account
  billing restriction (Actions run `45976523475` never started).
- [ ] **SEC-01 Owner MFA rollout.** Verify authentic owner enrollment,
  recovery/second-factor acceptance and documented break-glass procedures
  before mandating MFA. Keep alternate admin paths guarded.
- [ ] **MAIL-01 Production mailbox acceptance.** Owner approves sending
  identity and recipient; verify SPF, DKIM, DMARC, sender alignment, SMTP
  handoff, and actual recipient inbox acceptance. Never equate a submitted
  message with an opened/delivered email.
- [ ] **FUND-01 Approved giving flow.** Treasurer approves real payment
  destinations and campaign targets; test provider handoff, receipts, refunds,
  reversal and verified-gift reconciliation with actual provider evidence.
  Never create fake donations or approve unverified campaigns.
- [ ] **OPS-01 Lead ownership.** Mission owner reviews current unassigned and
  overdue genuine enquiries, selects authorised staff, and follows up with
  visitors. Do not assign or mark contacted automatically.
- [ ] **OPS-02 Shared VPS space.** Storage was roughly 91% utilised at the
  November 26, 2026 audit. Continue GitHub-first runtime-only releases and
  identify recoverable project-owned obsolete caches/releases with explicit
  rollback evidence; do not delete another project's files.

### P1 — Site effectiveness and genuine visitor journeys

- [x] **CONTENT-01 Wagtail editorial workspace.** Permission-aware page list,
  creation shortcuts, draft controls, navigation settings and improvement
  review queue released through PRs #34, #35 and #38.
- [x] **LEADS-01 Private response desk.** Owner triage, audited claim,
  scheduling, confirmed contact and guarded delegation released through
  PRs #36 and #37. Delegation is not proof of communication.
- [ ] **LEADS-02 Owner triage return-context — PR #41.** Preserve the
  selected triage filter and effective page after claim, delegation, schedule
  and attested contact with a strict allowlist; preserve idempotent audit
  behaviour. The implementation and **23 isolated regression tests passed**
  November 27, 2026. **Blocked by GATE-01**; not merged or deployed.
  Acceptance: successful executed GitHub quality gate, verified merge,
  guarded deployment and authenticated owner UI acceptance.
- [x] **EVENTS-01 Homepage discovery.** Real, published upcoming events only;
  truthful empty state, site scope and event privacy safeguards delivered
  through PR #39.
- [ ] **EVENTS-02 Event detail SEO and sharing — PR #40.** Event-specific
  safe JSON-LD, summary-based social previews and security tests are coded;
  17 isolated tests passed on Nov 26. **Blocked by GATE-01**; not merged or
  deployed. **Acceptance:** successful GitHub CI, reviewed merge, guarded
  deployment, live validation of an approved dated/located event if one exists.
- [ ] **CONTENT-02 Editorial evidence review.** Mission staff confirm
  historical programme claims, image rights, event details, team biographies
  and beneficiary privacy. Then publish genuine monthly updates with
  appropriate consent, not fabricated achievements.
- [ ] **MEASURE-01 Search visibility verification.** Owner verifies the
  actual Search Console property and submits a real verification token;
  inspect sitemap coverage, canonical paths and indexing reports. No
  invented search ranking, impression or click statistics.
- [ ] **MEASURE-02 Privacy-aware analytics.** Owner authorises and provides
  GA4 measurement settings; prove the script cannot load before visitor
  consent and accurately distinguish traffic, enquiries and verified gifts.
- [ ] **CONVERT-01 Event/partner/volunteer journeys.** For each published
  programme, verify mobile CTA visibility, form validation, consent, rate
  limiting, private lead capture, follow-up ownership, responsive errors and
  privacy-safe reporting. No promise of registration from an enquiry alone.
- [ ] **CONVERT-02 Campaign readiness.** Confirm owner-approved mission
  details, funding use, beneficiary-group description, venue/visual assets,
  financial goal, approved external provider links and CTA readiness;
  exercise both unavailable and approved states end to end.

### P2 — Accessibility, quality, operations and handover

- [ ] **UX-01 Ongoing visual QA.** Maintain legible mobile and desktop views,
  accessible parent/child navigation, focus styles, touch targets, readable
  content density, purposeful responsive cards and image semantics.
- [ ] **PERF-01 Speed and SEO.** Re-run device-specific Lighthouse and
  live sitemap/media/structured-data crawl; fix measurable regressions rather
  than asserting traffic or donation increases. Target high real-user
  performance with no expensive recurring services.
- [ ] **TEST-01 Full regression coverage.** Maintain site-scoped Wagtail
  access, forms, CRM, donation approvals, reports, image/media integrity,
  content and date-boundary tests in GitHub CI. Eliminate time-sensitive
  test flakes without weakening actual production validation.
- [ ] **RELEASE-01 Reproducible GitHub-first release.** Review how the current
  quality gate and safeguarded deploy package runtime files, backup and
  rollback, and adopt checksum-verified minimal artifacts where feasible.
  VPS serves production, not the main build/test worktree.
- [ ] **RECOVERY-01 Restore rehearsal.** Rehearse a private backup restore
  against non-production targets and verify PostgreSQL/media/config separation;
  never overwrite live records during a drill.
- [ ] **HANDOVER-01 Editor and owner UAT.** Walk an authorised owner through
  page edit/preview/publish, navigation, event posting, enquiry follow-up,
  source measurement, reconciled giving and incident recovery. Obtain
  written decisions for unresolved P0 owner-dependent items.

## Execution policy

Where an item is blocked (especially account billing, approved financial
information, mailbox identity or MFA enrollment), do not guess or override
it. Continue a different unblocked task in a reviewed branch with isolated
regressions; keep production on the last verified release. The website is a
responsive web/CMS platform; native desktop and mobile apps are not part of
this project's current scope. Never describe a documented workflow as
functionally complete without implementation, test, and release evidence.
