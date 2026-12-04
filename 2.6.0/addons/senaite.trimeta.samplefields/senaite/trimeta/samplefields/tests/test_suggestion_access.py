# -*- coding: utf-8 -*-
"""Autorisations de lecture du dictionnaire partage, independantes des donnees."""
import json
import unittest

from AccessControl import Unauthorized
from senaite.trimeta.samplefields.browser import suggestions_api as views


class Response(object):
    def setHeader(self, key, value):
        pass


class Request(dict):
    response = Response()
    form = {"field": "Contract"}


class User(object):
    def __init__(self, name):
        self.name = name

    def getUserName(self):
        return self.name


class TestSuggestionAccess(unittest.TestCase):
    def setUp(self):
        self.permissions = set()
        self.client = None
        self.user = User("reception")
        self.context = object()
        self.patch(views, "getSecurityManager", lambda: self)
        self.patch(views.api, "get_current_user", lambda: self.user)
        self.patch(views.api, "get_current_client", lambda: self.client)
        self.patch(views.api, "get_portal", lambda: self.context)
        self.patch(views.suggestions, "list_suggestions", lambda field: ["fixture"])
        self.view = views.SuggestionsAPI(self.context, Request(REQUEST_METHOD="GET"))

    def patch(self, obj, name, value):
        self.addCleanup(setattr, obj, name, getattr(obj, name))
        setattr(obj, name, value)

    def checkPermission(self, permission, context):
        return permission in self.permissions

    def test_reader_without_reception_permission_is_denied(self):
        with self.assertRaises(Unauthorized):
            self.view()

    def test_client_is_denied_even_when_allowed_to_add_samples(self):
        self.client = object()
        self.permissions.add(views.AddAnalysisRequest)
        with self.assertRaises(Unauthorized):
            self.view()

    def test_internal_reception_can_read_but_cannot_administer(self):
        self.permissions.add(views.AddAnalysisRequest)
        self.assertEqual(json.loads(self.view()), {"suggestions": ["fixture"], "token": None})
        self.view.request["REQUEST_METHOD"] = "POST"
        with self.assertRaises(Unauthorized):
            self.view()

    def test_anonymous_is_denied(self):
        self.user = User("Anonymous User")
        with self.assertRaises(Unauthorized):
            self.view()
