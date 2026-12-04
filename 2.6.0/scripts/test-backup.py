#!/usr/bin/env python3
"""Tests des archives: corruption, base absente et chemins dangereux."""
import importlib.util
import io
import pathlib
import tarfile
import runpy
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    'validate_backup', pathlib.Path(__file__).with_name('validate-backup.py'))
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


database = runpy.run_path(str(pathlib.Path(__file__).with_name("test-filestorage-fixture.py")))["database"]


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = pathlib.Path(self.tmp.name) / 'backup.tar.gz'

    def archive(self, entries):
        with tarfile.open(self.path, 'w:gz') as archive:
            for name, data in entries:
                member = tarfile.TarInfo(name)
                if data is None:
                    member.type = tarfile.DIRTYPE
                    data = b""
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))

    def test_complete_archive(self):
        self.archive([('filestorage/Data.fs', database()),
                      ('blobstorage', None), ('blobstorage/.layout', b'bushy')])
        validator.validate(self.path)

    def test_regular_file_cannot_stand_in_for_blob_directory(self):
        self.archive([('filestorage/Data.fs', database()), ('blobstorage', b'')])
        with self.assertRaises(ValueError):
            validator.validate(self.path)

    def test_signature_or_invalid_transaction_is_rejected(self):
        for data in (b'FS21test', database()[:-1], database()[:-8] + bytes(8)):
            self.archive([('filestorage/Data.fs', data), ('blobstorage', None)])
            with self.assertRaises(ValueError):
                validator.validate(self.path)

    def test_receiving_host_uses_identical_validation(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertEqual((root / 'scripts/validate-backup.py').read_bytes(),
                         (root / 'config/reseaux/usr/local/sbin/trimeta-validate-backup').read_bytes())

    def test_missing_blobs_is_rejected(self):
        self.archive([('filestorage/Data.fs', database())])
        with self.assertRaises(ValueError):
            validator.validate(self.path)

    def test_empty_database_is_rejected(self):
        self.archive([('filestorage/Data.fs', b'FS21'),
                      ('blobstorage', None), ('blobstorage/.layout', b'bushy')])
        with self.assertRaises(ValueError):
            validator.validate(self.path)

    def test_truncated_gzip_is_rejected(self):
        self.archive([('filestorage/Data.fs', database()),
                      ('blobstorage', None), ('blobstorage/.layout', b'bushy')])
        self.path.write_bytes(self.path.read_bytes()[:-8])
        with self.assertRaises(EOFError):
            validator.validate(self.path)

    def test_path_traversal_is_rejected(self):
        self.archive([('../escape', b'invalide')])
        with self.assertRaises(ValueError):
            validator.validate(self.path)

    def test_link_is_rejected(self):
        with tarfile.open(self.path, 'w:gz') as archive:
            member = tarfile.TarInfo('escape')
            member.type = tarfile.SYMTYPE
            member.linkname = '/etc'
            archive.addfile(member)
        with self.assertRaises(ValueError):
            validator.validate(self.path)


if __name__ == '__main__':
    unittest.main()
