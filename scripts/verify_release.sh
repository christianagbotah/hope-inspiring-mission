#!/usr/bin/env bash
# Deterministic offline gate for the Wagtail/Django nonprofit site.
# The isolated Django test settings use SQLite and never connect to the live VPS.
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export DJANGO_SETTINGS_MODULE=himsite.settings.test

echo "== Python syntax =="
python -m compileall -q home mission himsite search

echo "== Read-only public audit regression (offline) =="
python -m unittest discover -s scripts -p 'test_readonly_http.py' -v

echo "== Read-only security headers regression (offline) =="
python -m unittest discover -s scripts -p 'test_security_headers.py' -v

echo "== Read-only mail DNS inventory regression (offline) =="
python -m unittest discover -s scripts -p 'test_mail_dns.py' -v

echo "== Atomic backup integrity regression (offline) =="
python -m unittest discover -s scripts -p 'test_backup.py' -v

echo "== Workflow deployment-order regression (offline) =="
python -m unittest discover -s scripts -p 'test_public_site_workflow.py' -v

echo "== Read-only release parity regression (offline) =="
python -m unittest discover -s scripts -p 'test_release_parity.py' -v

echo "== Guarded production release safety (offline) =="
python -m unittest discover -s scripts -p 'test_guarded_deploy.py' -v

echo "== Synthetic browser report interpretation (offline) =="
python -m unittest discover -s scripts -p 'test_lighthouse_summary.py' -v

echo "== Public contrast and consent touch-target regression (offline) =="
python -m unittest discover -s scripts -p 'test_public_contrast_touch.py' -v

echo "== Complete public media integrity regression (offline) =="
python -m unittest discover -s scripts -p 'test_media_integrity.py' -v

echo "== Django configuration =="
python manage.py check

echo "== Model migration drift =="
python manage.py makemigrations --check --dry-run

echo "== Full regression suite (explicit *_tests.py modules) =="
python manage.py test \
  mission.tests \
  mission.admin_login_guard_tests \
  mission.brand_tests \
  mission.campaign_conversion_tests \
  mission.editable_navigation_tests \
  mission.editorial_health_tests \
  mission.editorial_priority_tests \
  mission.editorial_workspace_tests \
  mission.enquiry_mail_handoff_tests \
  mission.event_interest_tests \
  mission.event_schema_tests \
  mission.first_response_metrics_tests \
  mission.form_recovery_tests \
  mission.growth_followup_tests \
  mission.grouped_navigation_tests \
  mission.production_handover_tests \
  mission.end_to_end_acceptance_tests \
  mission.growth_tests \
  mission.giving_approval_tests \
  mission.impact_tests \
  mission.lead_ops_tests \
  mission.lead_triage_tests \
  mission.lead_delegation_tests \
  mission.release_info_tests \
  mission.mail_readiness_tests \
  mission.mail_smoke_tests \
  mission.mfa_config_tests \
  mission.staff_followups_tests \
  mission.newsletter_confirmation_tests \
  mission.navigation_tests \
  mission.ngo_schema_tests \
  mission.manual_followup_tests \
  mission.monthly_report_tests \
  mission.outreach_measurement_tests \
  mission.outreach_tests \
  mission.public_visibility_tests \
  mission.response_desk_tests \
  mission.security_headers_tests \
  mission.section_listing_tests \
  mission.sponsor_brief_tests \
  search.tests \
  home.homepage_query_tests \
  home.homepage_events_tests \
  home.tests \
  --noinput --verbosity=1

echo "== Staged MFA enrollment and administrator access regressions (isolated) =="
# Run this only with *test* database settings. Production MFA remains disabled
# unless its private owner-controlled environment explicitly enables it.
HIM_ADMIN_MFA_ENABLED=true HIM_ADMIN_MFA_REQUIRED=false \
  python manage.py check
HIM_ADMIN_MFA_ENABLED=true HIM_ADMIN_MFA_REQUIRED=false \
  python manage.py makemigrations --check --dry-run
HIM_ADMIN_MFA_ENABLED=true HIM_ADMIN_MFA_REQUIRED=false \
  python manage.py test mission.mfa_config_tests mission.mfa_enrollment_tests \
  --noinput --verbosity=1

echo "== MFA required mode: every editor must verify (isolated SQLite) =="
HIM_ADMIN_MFA_ENABLED=true HIM_ADMIN_MFA_REQUIRED=true \
  python manage.py check
HIM_ADMIN_MFA_ENABLED=true HIM_ADMIN_MFA_REQUIRED=true \
  python manage.py test mission.mfa_config_tests mission.mfa_enforcement_tests \
  --noinput --verbosity=1

echo "== Analytics cannot load without visitor consent =="
if ! command -v node >/dev/null 2>&1; then
  echo "Node.js is required to verify analytics consent." >&2
  exit 1
fi
node scripts/test_nav_hover.js
node scripts/test_analytics_consent.js

echo "PASS: isolated release quality gate; no production data or email accessed."
