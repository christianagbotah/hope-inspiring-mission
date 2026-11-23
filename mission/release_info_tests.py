"""Health revision reports the process startup code, never secrets or git changes."""
from unittest.mock import patch
from subprocess import CompletedProcess, TimeoutExpired

from django.test import TestCase

from mission.release_info import read_running_revision


class ProcessRevisionTests(TestCase):
    def test_revision_reader_accepts_only_full_git_sha(self):
        with patch("mission.release_info.subprocess.run", return_value=CompletedProcess(
            args=["git"], returncode=0, stdout="a" * 40 + "\n", stderr=""
        )) as proc:
            self.assertEqual(read_running_revision("/fake/project"), "a" * 40)
        self.assertEqual(proc.call_args.kwargs["timeout"], 2)
        self.assertNotIn("shell", proc.call_args.kwargs)

    def test_missing_git_timeout_and_bad_output_are_not_trusted(self):
        with patch("mission.release_info.subprocess.run", side_effect=FileNotFoundError()):
            self.assertEqual(read_running_revision("/fake"), "unavailable")
        with patch("mission.release_info.subprocess.run", side_effect=TimeoutExpired("git", 2)):
            self.assertEqual(read_running_revision("/fake"), "unavailable")
        for output in ("", "branch main", "a" * 39, "a" * 40 + " extras"):
            with self.subTest(output=output):
                with patch("mission.release_info.subprocess.run", return_value=CompletedProcess(
                    args=["git"], returncode=0, stdout=output, stderr=""
                )):
                    self.assertEqual(read_running_revision("/fake"), "unavailable")

    def test_health_endpoint_reports_process_revision_without_caching(self):
        with patch("mission.release_info.RUNNING_REVISION", "f" * 40):
            result = self.client.get("/healthz/")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), {
            "status": "ok", "service": "hope-mission-wagtail", "revision": "f" * 40
        })
        self.assertIn("no-store", result["Cache-Control"])
        self.assertIn("noindex", result["X-Robots-Tag"])
        self.assertNotIn("database", result.content.decode().lower())

    def test_old_worker_can_report_old_revision_after_repository_changes(self):
        # The view reads a frozen module constant. It does not run git again
        # on every HTTP request, which would hide a missing worker restart.
        with patch("mission.release_info.RUNNING_REVISION", "1" * 40):
            with patch("mission.release_info.subprocess.run") as proc:
                self.assertEqual(self.client.get("/healthz/").json()["revision"], "1" * 40)
                self.assertEqual(self.client.get("/healthz/").json()["revision"], "1" * 40)
                proc.assert_not_called()
