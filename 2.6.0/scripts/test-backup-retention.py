#!/usr/bin/env python3

import hashlib
import os
import subprocess
import sys
import tempfile
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "backup-retention.py"


class RetentionTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.home = Path(self.temp.name)
        self.daily = (
            self.home / ".local/share/trimeta-lims/backups/daily"
        )
        self.daily.mkdir(parents=True, mode=0o700)

    def archive(self, age, number):
        date = datetime.now(timezone.utc) - timedelta(days=age)

        name = "senaite-data-%s-%d.tar.gz" % (
            date.strftime("%Y%m%d-%H%M%S"), number
        )

        path = self.daily / name
        data = b"synthetic retention test"

        path.write_bytes(data)
        path.chmod(0o600)

        checksum = Path(str(path) + ".sha256")

        checksum.write_text(
            hashlib.sha256(data).hexdigest() + "  " + name + "\n"
        )
        checksum.chmod(0o600)

        return path

    def run_retention(self):
        before = sorted(p.name for p in self.daily.iterdir())

        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            env=dict(os.environ, HOME=str(self.home)),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        after = sorted(p.name for p in self.daily.iterdir())

        self.assertEqual(before, after)

        return result

    def test_empty(self):
        result = self.run_retention()
        self.assertEqual(result.returncode, 0)
        self.assertIn("Archives conservees : 0", result.stdout)

    def test_minimum_keep(self):
        for i in range(10):
            self.archive(40 + i, i)

        result = self.run_retention()
        self.assertEqual(result.returncode, 0)
        self.assertIn("Candidates a la retention : 3", result.stdout)
        self.assertIn("Archives conservees : 7", result.stdout)

    def test_recent_archives(self):
        for i in range(10):
            self.archive(i + 1, i)

        result = self.run_retention()
        self.assertEqual(result.returncode, 0)
        self.assertIn("Candidates a la retention : 0", result.stdout)
        self.assertIn("Archives conservees : 10", result.stdout)

    def test_missing_checksum(self):
        archive = self.archive(40, 1)
        Path(str(archive) + ".sha256").unlink()

        self.assertNotEqual(self.run_retention().returncode, 0)

    def test_corrupted_archive(self):
        archive = self.archive(40, 1)
        archive.write_bytes(b"corrupted")

        self.assertNotEqual(self.run_retention().returncode, 0)

    def test_orphan_checksum(self):
        archive = self.archive(40, 1)
        archive.unlink()

        self.assertNotEqual(self.run_retention().returncode, 0)

    def test_pending_publication(self):
        (self.daily / ".pending.test").mkdir()

        self.assertNotEqual(self.run_retention().returncode, 0)

    def test_invalid_permissions(self):
        archive = self.archive(40, 1)
        archive.chmod(0o644)

        self.assertNotEqual(self.run_retention().returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
