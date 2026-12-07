# -*- coding: utf-8 -*-
"""Verifie les revisions courantes avec la ZODB de l'image SENAITE 2.6."""
import os
import pickletools
import shutil
import tempfile

from ZODB.FileStorage import FileStorage
from ZODB.blob import FilesystemHelper
from ZODB.serialize import referencesf
from ZODB.utils import z64


def verify(root):
    # Ignorer tout index auxiliaire du volume. Reconstruire en lecture seule.
    scratch = tempfile.mkdtemp()
    try:
        database = os.path.join(scratch, "Data.fs")
        os.symlink(os.path.join(root, "filestorage", "Data.fs"), database)
        storage = FileStorage(database, read_only=True)
        try:
            storage.getTid(z64)
            blobs = FilesystemHelper(os.path.join(root, "blobstorage"))
            cursor = None
            count = 0
            while True:
                oid, tid, data, cursor = storage.record_iternext(cursor)
                for target in referencesf(data):
                    storage.getTid(target)
                # Le premier pickle contient la classe. Examiner les opcodes
                # sans charger de classe ni executer le contenu des objets.
                if b"ZODB.blob" in data and any(
                        op.name == "GLOBAL" and arg == "ZODB.blob Blob"
                        for op, arg, pos in pickletools.genops(data)):
                    filename = blobs.getBlobFilename(oid, tid)
                    if not os.path.isfile(filename):
                        raise ValueError("Blob reference absent")
                    count += 1
                if cursor is None:
                    break
            print("References ZODB et %d blobs courants verifies" % count)
        finally:
            storage.close()
    finally:
        shutil.rmtree(scratch)


if __name__ == "__main__":
    verify("/data")
