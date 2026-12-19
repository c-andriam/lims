#!/usr/bin/env python3

import os
import sys
import signal
import subprocess
import tempfile
import time

from pathlib import Path
from contextlib import suppress

script = Path(__file__).resolve().parent / "with-storage-lock.sh"

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    env = dict(os.environ, HOME=tmp)

    child = """
import os
import time
from pathlib import Path

home = Path(os.environ["HOME"])

(home / "ready.tmp").write_text(str(os.getppid()))
(home / "ready.tmp").rename(home / "ready")

while not (home / "release").exists():
    time.sleep(0.05)
"""

    process = subprocess.Popen(
        ["sh", str(script), sys.executable, "-c", child],
        env=env,
        start_new_session=True
    )

    def probe():
        return subprocess.run(
            ["sh", str(script), "true"],
            env=env,
            capture_output=True,
            timeout=5
        ).returncode

    try:
        for _ in range(100):
            if (home / "ready").exists():
                break
            time.sleep(0.05)

        holder = int((home / "ready").read_text())

        assert Path(
            f"/proc/{holder}/comm"
        ).read_text().strip() == "flock"

        assert os.getpgid(holder) == process.pid

        assert probe() == 75
        report = subprocess.run(["make", "-s", "lock-status"],
                                cwd=script.parents[2], env=env, capture_output=True,
                                text=True, timeout=5)
        assert report.returncode and ("PID %s " % holder) in report.stdout, report
        assert "ready.tmp" not in report.stdout

        for target in ("start", "up", "stop", "down", "restart",
                       "deploy", "redeploy-instance", "first-setup", "clean"):
            result = subprocess.run(
                ["make", "-s", target, "ENGINE=false", "COMPOSE=false"],
                cwd=script.parents[1], env=env, capture_output=True,
                text=True, timeout=5)
            assert result.returncode and "operation de stockage deja en cours" in result.stderr, target

        print("H04.7.1 - Verrou initial actif : OK")

        os.kill(holder, signal.SIGKILL)

        process.wait(timeout=5)

        assert probe() == 75

        print("H04.7.2 - Verrou conserve apres SIGKILL : OK")

        (home / "release").touch()

        for _ in range(100):
            status = probe()

            if status == 0:
                break

            assert status == 75
            time.sleep(0.05)

        assert status == 0
        subprocess.run(["make", "-s", "lock-status"], cwd=script.parents[2],
                       env=env, check=True, timeout=5)

        subprocess.run(["sh", str(script), "sh", str(script), "true"],
                       env=env, check=True, timeout=5)
        print("H04.7.3 - Verrou libere apres operation : OK")

    finally:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)

        process.wait(timeout=5)

print("MP02-H04.7 - 3/3 tests valides")
