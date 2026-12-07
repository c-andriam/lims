# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.contributors import (
    contributors_for_revision,
)

R0 = "a" * 64
R1 = "b" * 64
R2 = "c" * 64
R3 = "d" * 64


class TestSecurityContributors(unittest.TestCase):

    def test_single_contributor(self):
        self.assertEqual(
            contributors_for_revision(
                R0, R1, [(R0, R1, "ANA-001")]
            ),
            ("ANA-001",),
        )

    def test_multiple_contributors(self):
        self.assertEqual(
            contributors_for_revision(R0, R2, [
                (R0, R1, "ANA-001"),
                (R1, R2, "ANA-002"),
            ]),
            ("ANA-001", "ANA-002"),
        )

    def test_repeated_contributor(self):
        self.assertEqual(
            contributors_for_revision(R0, R3, [
                (R0, R1, "ANA-001"),
                (R1, R2, "ANA-002"),
                (R2, R3, "ANA-001"),
            ]),
            ("ANA-001", "ANA-002"),
        )

    def test_empty_history(self):
        self.assertIsNone(
            contributors_for_revision(R0, R1, [])
        )

    def test_missing_actor(self):
        self.assertIsNone(
            contributors_for_revision(
                R0, R1, [(R0, R1, None)]
            )
        )

    def test_invalid_revision(self):
        self.assertIsNone(
            contributors_for_revision(
                R0, "invalid", [(R0, "invalid", "ANA-001")]
            )
        )

    def test_broken_revision_chain(self):
        self.assertIsNone(
            contributors_for_revision(R0, R3, [
                (R0, R1, "ANA-001"),
                (R2, R3, "ANA-002"),
            ])
        )

    def test_unrecorded_modification(self):
        self.assertIsNone(
            contributors_for_revision(
                R0, R2, [(R0, R1, "ANA-001")]
            )
        )

    def test_no_change_event(self):
        self.assertIsNone(
            contributors_for_revision(
                R0, R0, [(R0, R0, "ANA-001")]
            )
        )

    def test_reverted_result_preserves_contributors(self):
        self.assertEqual(
            contributors_for_revision(R0, R0, [
                (R0, R1, "ANA-001"),
                (R1, R0, "ANA-002"),
            ]),
            ("ANA-001", "ANA-002"),
        )


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityContributors
    )
