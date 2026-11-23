"""Offline, network-free release parity probe regression."""
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import check_release_parity as parity


SHA = "b" * 40


class FakeResponse:
    def __init__(self, payload, *, dest="https://www.hopeinspiringmission.org/healthz/", status=200):
        self.status = status
        self.destination = dest
        self.data = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def geturl(self):
        return self.destination

    def read(self, limit=-1):
        return self.data[:limit]


class ReleaseParityTests(unittest.TestCase):
    def test_valid_health_match_only_at_exact_commit(self):
        doc = {"status": "ok", "service": "hope-mission-wagtail", "revision": SHA}
        with patch("check_release_parity.urlopen", return_value=FakeResponse(doc)) as get:
            result = parity.audit("https://www.hopeinspiringmission.org", SHA)
        self.assertTrue(result["matched"])
        self.assertEqual(result["observed_revision"], SHA)
        self.assertTrue(result["read_only"])
        self.assertEqual(get.call_args.args[0].get_method(), "GET")
        self.assertEqual(
            get.call_args.args[0].full_url,
            "https://www.hopeinspiringmission.org/healthz/",
        )

    def test_old_worker_is_detected_as_not_deployed(self):
        doc = {"status": "ok", "service": "hope-mission-wagtail", "revision": "a" * 40}
        with patch("check_release_parity.urlopen", return_value=FakeResponse(doc)):
            r = parity.audit("https://www.hopeinspiringmission.org", SHA)
        self.assertFalse(r["matched"])
        self.assertEqual(r["observed_revision"], "a" * 40)

    def test_unavailable_revision_does_not_claim_healthy_deployment(self):
        for bad in ("unavailable", None, "", "a" * 7):
            with self.subTest(bad=bad):
                doc = {"status": "ok", "service": "hope-mission-wagtail", "revision": bad}
                with patch("check_release_parity.urlopen", return_value=FakeResponse(doc)):
                    self.assertFalse(parity.audit("https://www.hopeinspiringmission.org", SHA)["matched"])

    def test_other_site_redirect_or_wrong_service_fails(self):
        doc = {"status": "ok", "service": "hope-mission-wagtail", "revision": SHA}
        with patch("check_release_parity.urlopen", return_value=FakeResponse(
            doc, dest="https://elsewhere.invalid/healthz/"
        )):
            self.assertFalse(parity.audit("https://www.hopeinspiringmission.org", SHA)["matched"])
        with patch("check_release_parity.urlopen", return_value=FakeResponse(
            dict(doc, service="other-service")
        )):
            self.assertFalse(parity.audit("https://www.hopeinspiringmission.org", SHA)["matched"])

    def test_untrusted_host_never_queries_network(self):
        for host in (
            "http://www.hopeinspiringmission.org",
            "https://evil.invalid", "https://www.hopeinspiringmission.org:8000",
            "https://www.hopeinspiringmission.org@evil.invalid",
            "https://www.hopeinspiringmission.org/staff/",
        ):
            with self.subTest(host=host):
                with patch("check_release_parity.urlopen") as get:
                    with self.assertRaises(ValueError):
                        parity.audit(host, SHA)
                    get.assert_not_called()

    def test_invalid_revision_is_rejected_before_network(self):
        with patch("check_release_parity.urlopen") as get:
            with self.assertRaises(ValueError):
                parity.audit("https://www.hopeinspiringmission.org", "b" * 7)
            get.assert_not_called()

    def test_command_prints_no_secrets_and_uses_failure_code_on_mismatch(self):
        with patch("check_release_parity.urlopen", return_value=FakeResponse({
            "status": "ok", "service": "hope-mission-wagtail", "revision": "a" * 40
        })):
            with patch.object(sys, "argv", ["check_release_parity.py", "--expected", SHA]):
                stream = io.StringIO()
                with redirect_stdout(stream):
                    code = parity.main()
        self.assertEqual(code, 1)
        result = json.loads(stream.getvalue())
        self.assertEqual(result["observed_revision"], "a" * 40)
        self.assertEqual(result["expected_revision"], SHA)
        self.assertNotIn("password", stream.getvalue().lower())
        self.assertNotIn("secret", stream.getvalue().lower())


if __name__ == "__main__":
    unittest.main()
