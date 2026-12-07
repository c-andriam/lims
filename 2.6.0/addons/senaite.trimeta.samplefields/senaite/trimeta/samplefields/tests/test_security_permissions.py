# -*- coding: utf-8 -*-
import os
import unittest
import xml.etree.ElementTree as ET

from senaite.trimeta.samplefields.security.policy import (
    REQUIRED_CAPABILITIES,
)
from senaite.trimeta.samplefields.security.permissions import (
    PERMISSIONS_BY_CAPABILITY,
)

ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

NS = "{http://namespaces.zope.org/zope}"


class TestSecurityPermissions(unittest.TestCase):

    def test_all_capabilities_have_permissions(self):
        self.assertEqual(
            set(REQUIRED_CAPABILITIES.values()),
            set(PERMISSIONS_BY_CAPABILITY),
        )

    def test_permission_titles_are_unique(self):
        titles = list(PERMISSIONS_BY_CAPABILITY.values())

        self.assertEqual(len(titles), len(set(titles)))

    def test_zcml_matches_permission_constants(self):
        path = os.path.join(
            ROOT, "security", "configure.zcml"
        )

        permissions = ET.parse(path).getroot().findall(
            NS + "permission"
        )

        titles = [p.get("title") for p in permissions]
        identifiers = [p.get("id") for p in permissions]

        self.assertEqual(
            sorted(titles),
            sorted(PERMISSIONS_BY_CAPABILITY.values()),
        )

        self.assertEqual(
            len(identifiers), len(set(identifiers))
        )

        for identifier in identifiers:
            self.assertTrue(
                identifier.startswith("senaite.trimeta.")
            )

    def test_security_package_is_included(self):
        path = os.path.join(ROOT, "configure.zcml")
        root = ET.parse(path).getroot()

        includes = [
            node.get("package")
            for node in root.findall(NS + "include")
        ]

        self.assertEqual(includes.count(".security"), 1)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityPermissions
    )
