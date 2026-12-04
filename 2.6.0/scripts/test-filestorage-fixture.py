#!/usr/bin/env python3
"""Petit flux FS21 structurel pour les tests des scripts de stockage."""
import struct
import sys
from pathlib import Path


def database(description=b"fixture"):
    tid = struct.pack(">Q", 1)
    payload = b"N."
    record = struct.pack(">8s8sQQHQ", bytes(8), tid, 0, 4, 0, len(payload)) + payload
    length = 23 + len(description) + len(record)
    header = struct.pack(">8sQcHHH", tid, length, b" ", 0, len(description), 0)
    return b"FS21" + header + description + record + struct.pack(">Q", length)


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes(database(sys.argv[2].encode("ascii")))
