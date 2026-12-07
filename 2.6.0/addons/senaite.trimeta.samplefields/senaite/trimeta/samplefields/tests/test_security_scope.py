# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.scope import (
    check_object_scope,
)


class Context(object):

    def __init__(self, roles=None, permissions=None):

        if roles is None:
            roles = ("Authenticated", "Verifier")

        if permissions is None:
            permissions = (
                "View",
                "senaite.core: View Results",
            )

        self.roles = roles
        self.permissions = permissions


class User(object):

    def getId(self):
        return "TECH-001"

    def getRolesInContext(self, context):
        return context.roles


class SecurityManager(object):

    def getUser(self):
        return User()

    def checkPermission(self, permission, context):
        return int(permission in context.permissions)


class TestSecurityScope(unittest.TestCase):

    def setUp(self):
        self.manager = SecurityManager()

    def check(self, objects):
        return check_object_scope(self.manager, objects)

    def test_single_authorized_object(self):
        self.assertIs(self.check([Context()]), True)

    def test_multiple_authorized_objects(self):
        self.assertTrue(self.check([
            Context(),
            Context(),
            Context(),
        ]))

    def test_empty_scope(self):
        self.assertFalse(self.check([]))

    def test_missing_object(self):
        self.assertFalse(self.check([
            Context(), None
        ]))

    def test_missing_view_permission(self):
        self.assertFalse(self.check([
            Context(permissions=(
                "senaite.core: View Results",
            ))
        ]))

    def test_missing_results_permission(self):
        self.assertFalse(self.check([
            Context(permissions=("View",))
        ]))

    def test_mixed_scope_denied(self):
        self.assertFalse(self.check([
            Context(),
            Context(permissions=()),
            Context(),
        ]))

    def test_excluded_contextual_roles(self):
        for role in (
                "Client", "ClientGuest",
                "Manager", "Site Administrator",
                "Anonymous"):

            self.assertFalse(self.check([
                Context(),
                Context(roles=("Authenticated", role)),
            ]))

    def test_invalid_scope_collection(self):
        for value in (None, "", {}, Context()):
            self.assertFalse(self.check(value))


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityScope
    )
