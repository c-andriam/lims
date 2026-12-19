"""Exercise both make entry points without a daemon or laboratory data."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FAKE = r'''#!/usr/bin/env python3
import json, sys, os
from pathlib import Path
a = sys.argv[1:]
with open("events", "a") as log:
    print(*a, file=log)
def exists(name):
    return Path(name).exists()
app = "senaite"
proxy = "senaite-https"
owner = Path("owner").read_text() if exists("owner") else "260"
historical = owner in ("senaite", "lims-trimeta")
vol = "senaite_senaite_data" if historical else owner + "_senaite-data"
# Local Podman-style path only. The historical Docker migration is a
# separate shell transaction that must retain its nested backup lock.
if not historical and (a[0] == "ps" or (a[0] == "compose" and "up" in a)):
    lock = Path.home() / ".local/share/trimeta-lims/operations.lock"
    assert not any(p.resolve() == lock for p in Path("/proc/self/fd").iterdir()), "engine inherited lock"
if a[0] == "ps":
    if "--filter" not in a:
        for n in (app, proxy, "senaite-legacy"):
            if exists(n): print(n)
    elif "writer" in os.environ and a[2].startswith("volume="): print("other")
elif a[:2] == ["volume","ls"]:
    if exists(app): print(vol)
    if owner == "limsfedora": print("260_senaite-data")
elif a[:2] == ["container","inspect"]:
    name = a[-1]
    if not exists(name): sys.exit(1)
    project = "lims-existing-https" if name == proxy and historical else owner
    running = Path(name).read_text() == "running"
    print(json.dumps([dict(Id=name, Config=dict(Labels={"com.docker.compose.project":project, "com.docker.compose.service":name}),
          State=dict(Status="running" if running else "exited", Running=running),
          Mounts=[dict(Destination="/data",Name=vol),
                  dict(Destination="/home/senaite/senaitelims/src/senaite.trimeta.samplefields",
                       Source=str(Path("addons/senaite.trimeta.samplefields").resolve()))])]))
elif a[0] == "inspect":
    print("sha256:test" if ".Image" in a[2] else owner if "Labels" in a[2] else "true" if "Running" in a[2] else vol)
elif a[:2] == ["image","inspect"]: print("sha256:test")
elif a[0] == "rename":
    Path(app).rename(a[-1])
    Path("owner").write_text("lims-trimeta")
elif a[0] in ("stop","start","restart"):
    Path(a[-1]).write_text("exited" if a[0]=="stop" else "running")
elif a[0] == "compose":
    if "up" in a:
        name = proxy if a[-1] == proxy else app
        Path(name).write_text("exited" if "--no-start" in a else "running")
    elif "run" in a:
        assert Path(app).read_text() == "exited"
        if os.getenv("FAIL") == "profile": sys.exit(1)
    elif not set(a).intersection({"config","version"}): sys.exit(2)
elif a[0] not in ("info","update","volume"): sys.exit(2)
'''


class Deployment(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "2.6.0"
        self.base.mkdir()
        shutil.copy(ROOT.parent / "Makefile", self.root)
        for name in ("Makefile", "trimeta.cfg", "Caddyfile", "Caddyfile.existing",
                     "compose.yml", "compose.production.yml"):
            shutil.copy(ROOT / name, self.base)
        scripts = self.base / "scripts"
        scripts.mkdir()
        for name in ("auto-deploy.py", "check-compose-service.sh", "with-storage-lock.sh",
                     "prepare-bootstrap.py", "deploy-trimeta.sh", "backup.sh"):
            shutil.copy(ROOT / "scripts" / name, scripts)
        for name in ("secure-entrypoint.sh", "protect-bootstrap-files.sh",
                     "apply-profile.py", "compile-mo.py", "fix-perms.sh", "existing-senaite.sh"):
            (scripts / name).touch()
        for name in ("backup-core", "wait-ready", "wait-https"):
            (scripts / (name + ".sh")).write_text(
                'set -e\n'
                'if [ "{0}" = backup-core ]; then sh scripts/with-storage-lock.sh --assert-held; fi\n'
                'echo {0} >> events\n[ "$FAIL" != {0} ]\n'
                'if [ -f {0}.once ]; then rm {0}.once; exit 1; fi\n'.format(name))
        tests = self.base / "addons/senaite.trimeta.samplefields/senaite/trimeta/samplefields/tests"
        tests.mkdir(parents=True)
        (tests.parent / "locales").mkdir()
        (scripts / "fix-perms.sh").write_text('echo "permissions $TARGET" >> events\n')
        (scripts / "compile-mo.py").write_text(
            'with open("events", "a") as f: print("compile-mo", file=f)\n')
        (tests / "run_pure.py").write_text('import os\nassert os.getenv("FAIL") != "tests"\n')
        # Never allow Compose discovery to reach a host daemon.
        for command in ("sh", "make", "python3", "mkdir", "stat", "flock", "sed",
                        "tail", "dirname", "grep", "rm", "curl", "timeout"):
            (self.root / command).symlink_to(shutil.which(command))
        docker = self.root / "docker"
        docker.write_text(FAKE)
        docker.chmod(0o755)

    def launch(self, success=True, child=False, target=None, **options):
        events = self.base / "events"
        events.write_text("")
        env = dict(HOME=str(self.root), PATH=str(self.root), **options)
        proc = subprocess.run(["make"] + ([target] if target else []), cwd=self.base if child else self.root, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        self.output = proc.stdout.decode()
        self.assertEqual(proc.returncode == 0, success, self.output)
        return events.read_text()

    def test_ubuntu_docker_with_orphan_compose_clients(self):
        for client in ("podman-compose", "docker-compose"):
            (self.root / client).symlink_to(shutil.which("false"))
        events = self.launch()
        self.assertIn("compose -p 260 -f compose.yml", events)
        self.assertIn("wait-https", events)

    def test_missing_engine_before_bootstrap(self):
        (self.root / "docker").unlink()
        (self.root / "podman-compose").symlink_to(shutil.which("false"))
        self.launch(False)
        self.assertIn("podman-compose present mais podman absent", self.output)
        self.assertFalse((self.base / ".private/bootstrap-password").exists())
        (self.root / "podman-compose").unlink()
        self.launch(False)
        self.assertIn("installer Docker avec Compose v2 ou Podman", self.output)

    def test_podman_pair_when_available(self):
        (self.root / "podman").symlink_to(self.root / "docker")
        (self.root / "podman-compose").symlink_to(shutil.which("true"))
        self.launch(child=True, target="debug")
        self.assertIn("Outil compose  : podman-compose", self.output)
        self.assertIn("Moteur conteneur: podman", self.output)
        (self.base / "senaite").write_text("running")
        self.launch(child=True, target="debug")
        self.assertIn("Outil compose  : docker compose", self.output)

    def test_install_repeat_stop_update(self):
        events = self.launch()
        self.assertIn("apply-profile.py", events)
        repair = "permissions addons/senaite.trimeta.samplefields"
        self.assertLess(events.index(repair), events.index("compile-mo"))
        self.assertLess(events.index("wait-ready"), events.rindex(repair))
        self.assertLess(events.rindex(repair), events.index("wait-https"))
        logs = self.launch(child=True)
        for key in ("stop ", "backup-core", "apply-profile.py", "restart "):
            self.assertNotIn(key, logs)
        (self.base / "senaite").write_text("exited")
        self.assertIn("start senaite\n", self.launch())
        (self.base / "trimeta.cfg").write_text("changed")
        logs = self.launch()
        self.assertLess(logs.index("stop --time"), logs.index("backup-core"))
        self.assertLess(logs.index("backup-core"), logs.index("REQUIRE_EXISTING_SITE=1"))

    def test_guard_and_recovery(self):
        self.launch()
        (self.base / "trimeta.cfg").write_text("changed")
        self.assertNotIn("stop ", self.launch(False, writer="1"))
        self.assertNotIn("stop ", self.launch(False, FAIL="tests"))
        self.assertIn("start senaite\n", self.launch(False, FAIL="backup-core"))
        self.assertNotIn("up -d", self.launch(False, FAIL="profile"))
        self.assertEqual((self.base / "senaite").read_text(), "exited")

    def test_targeted_restart(self):
        self.launch()
        (self.base / "wait-https.once").touch()
        logs = self.launch()
        self.assertIn("restart senaite-https", logs)
        self.assertNotIn("restart --time", logs)
        self.assertEqual(self.launch(False, FAIL="wait-ready").count("restart --time"), 1)

    def test_fedora_repair_after_interruption(self):
        (self.base / "owner").write_text("limsfedora")
        self.launch(COMPOSE_PROJECT_NAME="limsfedora")
        stamp = self.base / ".private/last-healthy.json"
        stamp.unlink()
        logs = self.launch(target="repair-https")
        for key in ("-p limsfedora", "--no-deps --force-recreate senaite-https", "wait-https"):
            self.assertIn(key, logs)
        for key in ("stop ", "backup-core", "apply-profile.py", "restart ", "260_senaite-data"):
            self.assertNotIn(key, logs)
        self.assertFalse(stamp.exists())
        self.assertIn("-p limsfedora", self.launch())
        self.assertNotIn("stop ", self.launch())

    def test_interrupt_then_repair(self):
        self.launch()
        script = self.base / "scripts/wait-https.sh"
        previous = script.read_text()
        script.write_text('kill -INT "$PPID"\nexit 1\n')
        self.launch(False, target="repair-https")
        script.write_text(previous)
        self.assertIn("wait-https", self.launch(target="repair-https"))

    def test_repair_guards(self):
        self.assertNotIn("up -d", self.launch(False, target="repair-https"))
        self.launch()
        self.assertNotIn("up -d", self.launch(False, target="repair-https", COMPOSE_PROJECT_NAME="foreign"))
        logs = self.launch(False, target="repair-https", FAIL="wait-https")
        self.assertEqual(logs.count("wait-https"), 1)
        self.assertNotIn("stop ", logs)
        (self.base / ".private/bootstrap-password").unlink()
        self.assertNotIn("up -d", self.launch(False, target="repair-https"))

    def test_migration(self):
        (self.base / "owner").write_text("senaite")
        (self.base / "senaite").write_text("running")
        self.assertNotIn("rename ", self.launch(False, FAIL="backup-core"))
        logs = self.launch()
        self.assertLess(logs.index("backup-core"), logs.index("rename senaite senaite-legacy"))
        self.assertLess(logs.index("rename senaite"), logs.index("apply-profile.py"))
        self.assertNotIn("rename ", self.launch())


if __name__ == "__main__":
    unittest.main()
