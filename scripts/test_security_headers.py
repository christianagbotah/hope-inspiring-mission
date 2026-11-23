"""Offline tests for the official-host, GET-only security smoke check."""
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import check_security_headers as audit


GOOD = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "private, no-store",
}


class Response:
    status = 200
    headers = GOOD

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class SecurityHeaderAuditTests(unittest.TestCase):
    def test_only_official_https_hosts(self):
        for base in (
            "http://www.hopeinspiringmission.org",
            "https://evil.example", "https://hopeinspiringmission.org.evil.example",
            "https://hopeinspiringmission.org@evil.example",
            "https://www.hopeinspiringmission.org:8443",
            "https://www.hopeinspiringmission.org/private",
            "https://www.hopeinspiringmission.org/?q=x",
        ):
            with self.subTest(base=base):
                with self.assertRaises(ValueError):
                    audit.validate_base(base)

    def test_admin_cache_is_mandatory(self):
        insecure = dict(GOOD, **{"Cache-Control": "public, max-age=3600"})
        self.assertTrue(audit.check_headers("/admin/login/", insecure))
        self.assertFalse(audit.check_headers("/admin/login/", GOOD))

    def test_missing_csp_and_antiframing_are_detected(self):
        insecure = dict(GOOD)
        insecure.pop("Content-Security-Policy")
        insecure.pop("X-Frame-Options")
        self.assertEqual(len(audit.check_headers("/", insecure)), 2)

    def test_public_and_admin_gets_only_no_secret_output(self):
        with patch("check_security_headers.urlopen", return_value=Response()) as call:
            with patch.object(sys, "argv", ["check_security_headers.py"]):
                output = io.StringIO()
                with redirect_stdout(output):
                    result = audit.main()
        self.assertEqual(result, 0)
        self.assertEqual(call.call_count, len(audit.PATHS))
        for args in call.call_args_list:
            self.assertEqual(args.args[0].get_method(), "GET")
        report = json.loads(output.getvalue())
        self.assertTrue(report["read_only"])
        self.assertEqual(report["issue_count"], 0)
        self.assertNotIn("set-cookie", output.getvalue().lower())

    def test_invalid_host_never_makes_network_request(self):
        with patch.object(sys, "argv", ["check_security_headers.py", "--base", "https://evil.example"]):
            with patch("check_security_headers.urlopen") as call:
                with redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        audit.main()
                call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
