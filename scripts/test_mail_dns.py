"""Offline tests for the public DNS-only mail readiness inventory."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from types import SimpleNamespace
from unittest.mock import patch

import audit_mail_dns as audit


class MailDnsAuditTests(unittest.TestCase):
    def test_no_mail_or_dns_write_commands(self):
        def fake_run(argv, **kwargs):
            self.assertEqual(argv[0], "dig")
            self.assertIn("+short", argv)
            self.assertTrue(kwargs["capture_output"])
            self.assertFalse(kwargs["check"])
            return SimpleNamespace(returncode=0, stdout='"v=spf1 -all"\n')

        self.assertEqual(audit.lookup(audit.DOMAIN, "TXT", runner=fake_run),
                         ["v=spf1 -all"])
        with self.assertRaises(ValueError):
            audit.lookup("other.example", "TXT", runner=fake_run)
        with self.assertRaises(ValueError):
            audit.lookup(audit.DOMAIN, "CNAME", runner=fake_run)

    def test_missing_spf_and_dmarc_remain_visible_blockers(self):
        report = audit.assess(["google-site-verification=abc"], ["10 mail.example."], [])
        self.assertEqual(report["spf_status"], "missing")
        self.assertEqual(report["dmarc_status"], "missing")
        self.assertTrue(report["mx_present"])
        self.assertEqual(report["dkim_status"], "unverified_requires_provider_selector")
        self.assertEqual(report["external_inbox_delivery"], "not_tested")

    def test_multiple_spf_is_not_mistaken_for_valid(self):
        report = audit.assess(["v=spf1 include:a.example -all",
                               "v=spf1 include:b.example -all"], [], [])
        self.assertEqual(report["spf_policy_count"], 2)
        self.assertEqual(report["spf_status"], "multiple_conflicting_policies")
        self.assertFalse(report["mx_present"])

    def test_one_spf_and_dmarc_does_not_claim_inbox_delivery(self):
        report = audit.assess(["v=spf1 -all"], ["10 mail.example."],
                              ["v=DMARC1; p=none"])
        self.assertEqual(report["spf_status"], "single_policy")
        self.assertEqual(report["dmarc_status"], "present")
        self.assertEqual(report["external_inbox_delivery"], "not_tested")

    def test_cli_is_fixed_domain_and_no_network_on_invalid_input(self):
        with patch.object(sys, "argv", ["audit_mail_dns.py", "--domain", "attacker.invalid"]):
            with patch("audit_mail_dns.lookup") as lookup:
                with redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        audit.main()
                lookup.assert_not_called()

    def test_cli_reports_read_only_findings(self):
        def fake_lookup(name, kind):
            return {
                (audit.DOMAIN, "TXT"): ["google-site-verification=x"],
                (audit.DOMAIN, "MX"): ["10 mail.hopeinspiringmission.org."],
                ("_dmarc." + audit.DOMAIN, "TXT"): [],
            }[(name, kind)]
        with patch.object(sys, "argv", ["audit_mail_dns.py"]):
            with patch("audit_mail_dns.shutil.which", return_value="/usr/bin/dig"):
                with patch("audit_mail_dns.lookup", side_effect=fake_lookup):
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(audit.main(), 0)
        report = json.loads(output.getvalue())
        self.assertTrue(report["read_only"])
        self.assertEqual(report["spf_status"], "missing")


if __name__ == "__main__":
    unittest.main()
