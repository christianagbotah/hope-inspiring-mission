"""Offline workflow contract: a main push must not race manual VPS deploy."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/public-site-audit.yml"


class PublicSiteWorkflowTests(unittest.TestCase):
    def test_public_checks_remain_on_push_and_schedule(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("branches: [main]", workflow)
        self.assertIn("schedule:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        for program in (
            "scripts/check_http.py",
            "scripts/check_security_headers.py",
            "scripts/audit_public_seo.py",
        ):
            self.assertIn(program, workflow)

    def test_parity_waits_for_deployment_not_a_push(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("if: github.event_name != 'push'", workflow)
        self.assertIn(
            'run: python scripts/check_release_parity.py --expected "${{ github.sha }}"',
            workflow,
        )
        self.assertIn("if: github.event_name == 'push'", workflow)
        self.assertEqual(workflow.count("scripts/check_release_parity.py"), 1)


if __name__ == "__main__":
    unittest.main()
