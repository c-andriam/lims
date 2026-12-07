# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.native import (
    read_native_facts,
)
from senaite.trimeta.samplefields.security.permissions import (
    VERIFY_TECHNICAL,
    APPROVE_FINAL,
    PUBLISH_COA,
)


class User(object):

    def __init__(self, user_id, roles):
        self.user_id = user_id
        self.roles = roles

    def getId(self):
        return self.user_id

    def getRolesInContext(self, context):
        return self.roles


class SecurityManager(object):

    def __init__(self, user, permissions):
        self.user = user
        self.permissions = permissions

    def getUser(self):
        return self.user

    def checkPermission(self, permission, context):
        return int(permission in self.permissions)


class TestSecurityNative(unittest.TestCase):

    def facts(self, roles=None, user_id="TECH-001",
              permissions=None, action="technical_verify",
              transition="verify"):

        if roles is None:
            roles = ("Authenticated", "Verifier")

        if permissions is None:
            permissions = (
                "View",
                "senaite.core: View Results",
                "senaite.core: Transition: Verify",
                VERIFY_TECHNICAL,
            )

        manager = SecurityManager(
            User(user_id, roles),
            permissions,
        )

        return read_native_facts(
            manager, object(), action, transition
        )

    def test_authenticated_verifier(self):
        facts = self.facts()
        self.assertTrue(facts["authenticated"])
        self.assertTrue(facts["native_allowed"])
        self.assertEqual(
            facts["capabilities"], ("verify_technical",)
        )

    def test_anonymous_denied(self):
        self.assertFalse(self.facts(
            roles=("Anonymous",)
        )["authenticated"])

    def test_missing_identity_denied(self):
        self.assertFalse(self.facts(
            user_id=None
        )["authenticated"])

    def test_external_clients_denied(self):
        for role in ("Client", "ClientGuest"):
            self.assertFalse(self.facts(
                roles=("Authenticated", role)
            )["authenticated"])

    def test_technical_administrators_denied(self):
        for role in ("Manager", "Site Administrator"):
            self.assertFalse(self.facts(
                roles=("Authenticated", role)
            )["authenticated"])

    def test_missing_authentication_role(self):
        self.assertFalse(self.facts(
            roles=("Verifier",)
        )["authenticated"])

    def test_missing_trimeta_permission(self):
        facts = self.facts(permissions=(
            "View",
            "senaite.core: View Results",
            "senaite.core: Transition: Verify",
        ))

        self.assertTrue(facts["native_allowed"])
        self.assertEqual(facts["capabilities"], ())

    def test_missing_native_permission(self):
        facts = self.facts(permissions=(
            "View",
            VERIFY_TECHNICAL,
        ))

        self.assertFalse(facts["native_allowed"])

    def test_missing_view_permission(self):
        facts = self.facts(permissions=(
            "senaite.core: View Results",
            "senaite.core: Transition: Verify",
            VERIFY_TECHNICAL,
        ))

        self.assertFalse(facts["native_allowed"])

    def test_retest_requires_additional_permission(self):
        self.assertFalse(self.facts(
            transition="retest"
        )["native_allowed"])

    def test_final_approval_permission(self):
        facts = self.facts(
            action="final_approve",
            transition=None,
            roles=("Authenticated", "LabManager"),
            permissions=(
                "View",
                "senaite.core: View Results",
                APPROVE_FINAL,
            ),
        )

        self.assertTrue(facts["native_allowed"])
        self.assertEqual(
            facts["capabilities"], ("approve_final",)
        )

    def test_publication_permission(self):
        for transition in (
                "prepublish", "publish", "republish"):

            facts = self.facts(
                action="publish",
                transition=transition,
                roles=("Authenticated", "Publisher"),
                permissions=(
                    "View",
                    "senaite.core: View Results",
                    "senaite.core: Transition: Publish Results",
                    PUBLISH_COA,
                ),
            )

            self.assertTrue(facts["native_allowed"])
            self.assertEqual(
                facts["capabilities"], ("publish_coa",)
            )

    def test_unknown_transition_denied(self):
        self.assertFalse(self.facts(
            transition="unknown"
        )["authenticated"])


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityNative
    )
