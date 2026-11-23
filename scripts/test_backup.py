"""Offline regression for atomic backup verification; never touches the VPS."""
import gzip
import hashlib
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
import io


SCRIPT = Path(__file__).resolve().parent / "backup.sh"


class BackupVerificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.snapshot = Path(self.tmp.name)
        (self.snapshot / "database.sql.gz").write_bytes(
            gzip.compress(b"-- isolated test SQL fixture\\nSELECT 1;\\n")
        )
        with tarfile.open(self.snapshot / "media.tar.gz", "w:gz") as archive:
            payload = b"safe media fixture"
            info = tarfile.TarInfo("media/sample.txt")
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        self.rehash()

    def rehash(self):
        lines = [
            f"{hashlib.sha256((self.snapshot / name).read_bytes()).hexdigest()}  {name}"
            for name in ("database.sql.gz", "media.tar.gz")
        ]
        (self.snapshot / "SHA256SUMS").write_text(
            "\\n".join(lines) + "\\n", encoding="utf-8"
        )

    def verify(self):
        return subprocess.run(
            ["bash", str(SCRIPT), "--verify-only", str(self.snapshot)],
            text=True, capture_output=True, timeout=12, check=False,
        )

    def test_valid_snapshot_is_accepted(self):
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HOPE_BACKUP_VERIFIED", result.stdout)

    def test_tampered_database_is_rejected(self):
        with (self.snapshot / "database.sql.gz").open("ab") as stream:
            stream.write(b"tamper")
        self.assertNotEqual(self.verify().returncode, 0)

    def test_invalid_gzip_rejected_even_with_matching_checksum(self):
        (self.snapshot / "database.sql.gz").write_bytes(b"not a gzip file")
        self.rehash()
        self.assertNotEqual(self.verify().returncode, 0)

    def test_invalid_media_archive_rejected_even_with_matching_checksum(self):
        (self.snapshot / "media.tar.gz").write_bytes(b"not a tar archive")
        self.rehash()
        self.assertNotEqual(self.verify().returncode, 0)

    def test_missing_checksum_file_rejected(self):
        (self.snapshot / "SHA256SUMS").unlink()
        self.assertNotEqual(self.verify().returncode, 0)

    def test_reject_unexpected_arguments(self):
        result = subprocess.run(
            ["bash", str(SCRIPT), "--unknown"], text=True,
            capture_output=True, timeout=12, check=False,
        )
        self.assertNotEqual(result.returncode, 0)
