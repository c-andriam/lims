# -*- coding: utf-8 -*-
"""Exercise the real preview entry point without starting Zope."""
import os
import runpy
import sys
import unittest
try:
    from unittest.mock import Mock, patch
except ImportError:
    from mock import Mock, patch


class NativePreview(object):
    def __call__(self):
        return "native"


class PreviewRouteTests(unittest.TestCase):
    def setUp(self):
        self.uid = "a" * 32
        self.manager = Mock()
        self.manager.getUser().getRolesInContext.return_value = ["Publisher"]
        self.api = Mock()
        self.api.get_current_client.return_value = None
        self.api.get_portal_type.return_value = "AnalysisRequest"
        self.api.get_uid.return_value = self.uid
        self.api.get_workflow_status_of.return_value = "published"
        self.sample = self.api.get_object_by_uid.return_value
        self.sample.absolute_url.return_value = "https://lims/clients/c1/S1"
        self.folder = object()
        interface = Mock()
        interface.providedBy.side_effect = lambda obj: obj is self.folder
        modules = {
            "AccessControl": Mock(Unauthorized=RuntimeError,
                                  getSecurityManager=lambda: self.manager),
            "bika.lims": Mock(api=self.api),
            "bika.lims.interfaces": Mock(IAnalysisRequestsFolder=interface),
            "senaite.core.permissions": Mock(ManageAnalysisRequests="manage"),
            "senaite.impress.ajax": Mock(AjaxPublishView=NativePreview),
            "senaite.impress.publishview": Mock(PublishView=NativePreview),
        }
        path = os.path.join(os.path.dirname(__file__), "..", "coa", "preview.py")
        with patch.dict(sys.modules, modules):
            self.view = runpy.run_path(path)["InternalPreview"]()
        self.view.context = self.folder
        self.view.request = Mock(form={"items": self.uid})
        self.view.request.get.return_value = "GET"

    def test_published_redirects_to_its_own_sample(self):
        self.view()
        self.view.request.response.redirect.assert_called_once_with(
            "https://lims/clients/c1/S1/publish?items=" + self.uid, status=302)
        self.view.context = self.sample
        self.assertEqual(self.view(), "native")

    def test_verified_and_client_context_stay_native(self):
        self.api.get_workflow_status_of.return_value = "verified"
        self.assertEqual(self.view(), "native")
        self.api.get_workflow_status_of.return_value = "published"
        self.view.context = object()
        self.assertEqual(self.view(), "native")

    def test_no_partial_selection_or_post_redirect(self):
        for items in (None, "", [self.uid, "b" * 32], self.uid + ",b", "../"):
            self.view.request.form["items"] = items
            self.assertEqual(self.view(), "native")
        self.view.request.form["items"] = self.uid
        self.view.request.get.return_value = "POST"
        self.assertEqual(self.view(), "native")
        self.assertFalse(self.api.get_object_by_uid.called)

    def test_unreadable_sample_and_external_user_denied(self):
        self.manager.checkPermission.side_effect = lambda perm, obj: obj is self.folder
        self.assertRaises(RuntimeError, self.view)
        self.api.get_current_client.return_value = object()
        self.assertRaises(RuntimeError, self.view)
        self.assertFalse(self.view.request.response.redirect.called)

    def test_mismatched_object_never_redirects(self):
        self.api.get_uid.return_value = "b" * 32
        self.assertEqual(self.view(), "native")
        self.api.get_object_by_uid.return_value = None
        self.assertEqual(self.view(), "native")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(PreviewRouteTests)
