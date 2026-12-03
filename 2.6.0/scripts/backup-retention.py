#!/usr/bin/env python3

import hashlib
import re
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path.home() / ".local/share/trimeta-lims/backups"
DAILY = ROOT / "daily"

CONFIG = (
    Path(__file__).resolve().parent.parent
    / "config/backup-policy.conf"
)

PATTERN = re.compile(
    r"senaite-data-(\d{8}-\d{6})-(\d+)\.tar\.gz"
)


def check_file(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Fichier non conforme : " + path.name)

    if stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise ValueError("Permissions invalides : " + path.name)


def verify_archive(archive):
    checksum = Path(str(archive) + ".sha256")

    check_file(archive)
    check_file(checksum)

    digest = hashlib.sha256()

    with archive.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)

    expected = digest.hexdigest() + "  " + archive.name + "\n"

    if checksum.read_text() != expected:
        raise ValueError("Empreinte invalide : " + archive.name)


def main():
    policy = {}

    for line in CONFIG.read_text().splitlines():
        line = line.strip()

        if line and not line.startswith("#"):
            key, value = line.split("=", 1)
            policy[key] = value

    days = int(policy["BACKUP_RETENTION_DAYS"])
    minimum = int(policy["BACKUP_MIN_KEEP"])

    if days < 1 or minimum < 1:
        raise ValueError("Politique de retention invalide.")

    if policy["BACKUP_AUTO_PRUNE"] != "no":
        raise ValueError("Suppression automatique non autorisee.")

    if DAILY.is_symlink() or not DAILY.is_dir():
        raise ValueError("Repertoire daily non conforme.")

    if stat.S_IMODE(DAILY.stat().st_mode) != 0o700:
        raise ValueError("Permissions daily invalides.")

    if list(DAILY.glob(".pending.*")):
        raise ValueError("Publication incomplete detectee.")

    archives = []

    for archive in DAILY.glob("*.tar.gz"):
        match = PATTERN.fullmatch(archive.name)

        if not match:
            raise ValueError("Nom inattendu : " + archive.name)

        verify_archive(archive)

        created = datetime.strptime(
            match.group(1), "%Y%m%d-%H%M%S"
        ).replace(tzinfo=timezone.utc)

        archives.append((created, archive))

    for checksum in DAILY.glob("*.tar.gz.sha256"):
        archive = checksum.with_suffix("")

        if not archive.is_file():
            raise ValueError("Empreinte orpheline : " + checksum.name)

    archives.sort(reverse=True)

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    candidates = [
        archive
        for created, archive in archives[minimum:]
        if created < cutoff
    ]

    print("MODE SIMULATION - aucune suppression")
    print("Archives verifiees : %d" % len(archives))
    print("Candidates a la retention : %d" % len(candidates))

    for archive in candidates:
        print("CANDIDAT : " + archive.name)

    print("Archives conservees : %d" %
          (len(archives) - len(candidates)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        raise SystemExit("ERREUR : %s" % exc)
