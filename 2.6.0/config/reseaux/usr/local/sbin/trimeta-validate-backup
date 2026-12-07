#!/usr/bin/env python3
"""Verifie l'archive complete avant de la publier ou de la restaurer."""
import argparse
import gzip
import pathlib
import struct
import tarfile


TRANSACTION = struct.Struct(">8sQcHHH")
RECORD = struct.Struct(">8s8sQQHQ")


def consume(stream, size):
    while size:
        block = stream.read(min(size, 1024 * 1024))
        if not block:
            raise ValueError("Donnees FileStorage tronquees")
        size -= len(block)


def validate_filestorage(stream, size):
    """Controle la structure FS21 sans deserialiser les objets du laboratoire."""
    if stream.read(4) != b"FS21":
        raise ValueError("Signature FileStorage invalide")
    position = 4
    root_record = False
    while position < size:
        header = stream.read(TRANSACTION.size)
        if len(header) != TRANSACTION.size:
            raise ValueError("Entete de transaction tronquee")
        _, length, status, user, description, extension = TRANSACTION.unpack(header)
        metadata = user + description + extension
        remaining = length - TRANSACTION.size - metadata
        if status not in (b" ", b"p", b"u") or remaining < 0 or position + length + 8 > size:
            raise ValueError("Transaction incomplete ou invalide")
        consume(stream, metadata)
        while remaining:
            if remaining < RECORD.size:
                raise ValueError("Entete objet tronquee")
            oid, _, previous, start, version, payload = RECORD.unpack(stream.read(RECORD.size))
            data_length = payload or 8
            record_pos = position + length - remaining
            if (start != position or version or previous >= record_pos
                    or data_length > remaining - RECORD.size):
                raise ValueError("Enregistrement FileStorage invalide")
            consume(stream, data_length)
            if oid == b"\x00" * 8 and payload and status != b"u":
                root_record = True
            remaining -= RECORD.size + data_length
        if stream.read(8) != struct.pack(">Q", length):
            raise ValueError("Fin de transaction invalide")
        position += length + 8
    if not root_record:
        raise ValueError("Aucun enregistrement racine FileStorage")


def validate(path):
    # Force aussi la verification du CRC gzip apres la fin du flux tar.
    with gzip.open(path, 'rb') as stream:
        while stream.read(1024 * 1024):
            pass
    found_db = False
    found_blobs = False
    names = set()
    count = 0
    with tarfile.open(path, 'r|gz') as archive:
        for member in archive:
            name = pathlib.PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts:
                raise ValueError('Chemin dangereux: ' + member.name)
            normalized = str(name)
            if name.parts and name.parts[0] == '.trimeta-restore-in-progress':
                raise ValueError('Marqueur de restauration interdit')
            if normalized in names:
                raise ValueError('Entree dupliquee: ' + member.name)
            names.add(normalized)
            if not (member.isdir() or member.isfile()):
                raise ValueError('Type de fichier refuse: ' + member.name)
            if normalized == 'blobstorage':
                if not member.isdir():
                    raise ValueError('blobstorage doit etre un repertoire')
                found_blobs = True
            if member.isfile():
                stream = archive.extractfile(member)
                if normalized == 'filestorage/Data.fs':
                    validate_filestorage(stream, member.size)
                    found_db = True
                else:
                    consume(stream, member.size)
                count += 1
    if not found_db or not found_blobs:
        raise ValueError('Archive incomplete: Data.fs et blobstorage requis')
    print('Structure verifiee: transactions FS21, repertoire blobstorage et %d fichiers' % count)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive')
    args = parser.parse_args()
    try:
        validate(args.archive)
    except (ValueError, OSError, tarfile.TarError, EOFError) as exc:
        parser.exit(1, 'ERREUR: %s\n' % exc)
