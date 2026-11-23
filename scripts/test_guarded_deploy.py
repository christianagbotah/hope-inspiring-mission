"""Non-destructive tests for the explicit, root-only Wagtail release helper.

Tests never execute the --apply path.
"""
import subprocess
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("deploy_production.sh")
TEXT = SCRIPT.read_text(encoding="utf-8")


class GuardedDeploymentTests(unittest.TestCase):
    def test_script_passes_bash_syntax_check(self):
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, timeout=4
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_is_safe_without_a_vps_or_root_access(self):
        result = subprocess.run(
            ["bash", str(SCRIPT), "--help"],
            capture_output=True, text=True, timeout=4,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("--plan", result.stdout)
        self.assertIn("--apply", result.stdout)
        self.assertIn("PLAN", result.stdout.upper() + TEXT[:200].upper())

    def test_invalid_apply_argument_refused_before_vps_lookup(self):
        for args in (
            [], ["--apply"], ["--apply", "bad"], ["--apply", "a" * 39],
            ["--apply", "a" * 41], ["--apply", "A" * 40],
            ["--apply", "a" * 40, "unexpected"], ["--plan", "extra"],
        ):
            with self.subTest(args=args):
                result = subprocess.run(
                    ["bash", str(SCRIPT), *args],
                    capture_output=True, text=True, timeout=4,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("HOPE_DEPLOY_REFUSED", result.stderr)
                self.assertNotIn("HOPE_RELEASE_START", result.stdout)

    def test_no_auto_pull_and_backup_is_before_any_mutation(self):
        self.assertIn("APP=/home/lightworld/webapps/hope-wagtail", TEXT)
        self.assertIn("git status --porcelain", TEXT)
        self.assertIn("refs/remotes/origin/main", TEXT)
        self.assertIn("EXPECTED_SHA", TEXT)
        self.assertIn("flock -n", TEXT)
        self.assertIn("bash scripts/backup.sh", TEXT)
        self.assertLess(TEXT.index("bash scripts/backup.sh"), TEXT.index(".venv/bin/python manage.py migrate"))
        self.assertLess(TEXT.index("bash scripts/backup.sh"), TEXT.index("systemctl restart"))
        self.assertLess(TEXT.index("bash scripts/backup.sh"), TEXT.index("manage.py collectstatic"))
        self.assertIn("check_release_parity.py", TEXT)
        self.assertIn("check_security_headers.py", TEXT)
        self.assertIn("audit_public_seo.py", TEXT)
        self.assertNotIn("\ngit pull ", TEXT)
        self.assertNotIn("\ngit fetch ", TEXT)


if __name__ == "__main__":
    unittest.main()
