# -*- coding: utf-8 -*-
"""Acces au journal de stock lie a l'instrument courant."""
from AccessControl import Unauthorized
from bika.lims import api
from Products.Five.browser import BrowserView
from senaite.trimeta.samplefields.browser.inventory import access, readable_instrument


class EquipmentStockView(BrowserView):

    def __call__(self):
        site = api.get_portal()
        if self.request.get('REQUEST_METHOD') != 'GET' or not access(site):
            raise Unauthorized('Equipment stock unavailable')
        uid = api.get_uid(self.context)
        readable_instrument(uid)
        self.request.response.setHeader('Cache-Control', 'private, no-store')
        return self.request.response.redirect(site.absolute_url() +
            '/@@trimeta-inventory?tab=journal&instrument_uid=' + uid)
