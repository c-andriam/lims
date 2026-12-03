#!/usr/bin/env python3

import os
import re
import secrets
import stat
import tempfile
from pathlib import Path

os.umask(0o077)

private = Path(__file__).resolve().parents[1] / ".private"
target = private / "bootstrap-password"


def validate():
    fd = os.open(
        target,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    )

    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())

        if not stat.S_ISREG(info.st_mode):
            raise ValueError()

        if info.st_uid != os.getuid():
            raise ValueError()

        if stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError()

        if not re.fullmatch(
            rb"[0-9a-f]{64}\n", stream.read(66)
        ):
            raise ValueError()


try:
    private.mkdir(mode=0o700, exist_ok=True)

    info = private.lstat()

    if not stat.S_ISDIR(info.st_mode):
        raise ValueError()

    if info.st_uid != os.getuid():
        raise ValueError()

    if stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError()

    try:
        validate()
        print("Secret local existant : conserve")

    except FileNotFoundError:
        fd, temporary = tempfile.mkstemp(dir=private)

        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(
                    (secrets.token_hex(32) + "\n").encode("ascii")
                )
                stream.flush()
                os.fsync(stream.fileno())

            try:
                os.link(temporary, target)
                print("Secret local : genere")
            except FileExistsError:
                print("Secret local existant : conserve")

        finally:
            os.unlink(temporary)

        validate()

    print("Configuration privee : OK")

except (OSError, ValueError):
    raise SystemExit(
        "ERREUR : configuration privee absente ou non securisee."
    )
