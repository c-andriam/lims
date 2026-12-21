# -*- coding: utf-8 -*-
"""Sample-local, auditable links to the stock journal (no consumption)."""
from __future__ import unicode_literals

import datetime
from copy import deepcopy
import hashlib
import json

import transaction
from Acquisition import aq_base
from AccessControl import Unauthorized, getSecurityManager
from bika.lims import api
from plone.protect import CheckAuthenticator, createToken
from plone.protect.authenticator import AuthenticatorView
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from Products.statusmessages.interfaces import IStatusMessage
from zope.annotation.interfaces import IAnnotations

from .. import inventory as inv
from ..compat import to_text
from ..security.ledger import local_attributes, read_ledger
from ..security.resolver import protect_read
from ..security.scope import check_object_scope
from .inventory import STORE, access

ATTRIBUTE = '_trimeta_reagent_links_v1'


def visible(sample):
    return bool(access(api.get_portal()) and
                check_object_scope(getSecurityManager(), (sample,)))


def editable(sample):
    from .sample_excel import allowed
    if not visible(sample) or not allowed(sample):
        return False
    if api.get_workflow_status_of(sample) not in ('sample_received', 'to_be_verified'):
        return False
    if sample.getParentAnalysisRequest() or sample.getDescendants(all_descendants=True):
        return False
    ledger = read_ledger(sample) or {}
    return not (ledger.get('technical_verifications') or ledger.get('approvals'))


def history_for(sample):
    """Read only sample-local evidence, activating ZODB ghosts first."""
    history = local_attributes(aq_base(sample)).get(ATTRIBUTE, ())
    if not isinstance(history, tuple):
        raise ValueError("Invalid stored reagent history")
    return deepcopy(history)


class ReagentLinksView(BrowserView):
    template = ViewPageTemplateFile(str('templates/reagent_links.pt'))

    def signature(self):
        payload = [api.get_uid(self.context), len(self.history),
                   self.store['revision'] if self.store is not None else 0]
        return str('trimeta-reagent-links-v1-') + hashlib.sha256(
            json.dumps(payload, ensure_ascii=True).encode('ascii')).hexdigest()

    def __call__(self):
        from .journal_display import Display
        self.display = Display()
        sample = self.context
        request = self.request
        if not visible(sample):
            raise Unauthorized('Reagent traceability access denied')
        request.response.setHeader('Cache-Control', 'private, no-store')
        method = request.get('REQUEST_METHOD')
        if method not in ('GET', 'POST'):
            raise Unauthorized('Unsupported method')
        protect_read(sample)
        self.history = history_for(sample)
        self.store = IAnnotations(api.get_portal()).get(STORE)
        if self.store is not None:
            protect_read(self.store)
        self.editable = editable(sample)
        self.sample_url = sample.absolute_url()
        self.url = self.sample_url + '/@@trimeta-reagent-links'
        self.today = datetime.datetime.utcnow().strftime('%Y-%m-%d')
        if method == 'POST':
            CheckAuthenticator(request)
            if not self.editable:
                raise Unauthorized('Reagent traceability is read-only')
            point = transaction.savepoint(optimistic=True)
            try:
                self.submit()
            except inv.Refused as exc:
                point.rollback()
                IStatusMessage(request).addStatusMessage(
                    'Aucune écriture. ' + to_text(exc.args[0]), type='error')
            return request.response.redirect(self.url, status=303)
        self.active = inv.active_reagent_links(self.history)
        self.entries = list(reversed(self.history))
        self.candidates = []
        if self.editable:
            for revision, event in sorted(inv.current_reagent_events(self.store).items()):
                evidence = inv.reagent_evidence(event)
                self.candidates.append(dict(evidence,
                    label='%s · %s · lot %s (r%d)' % (
                        evidence['stock_code'], evidence['name'], evidence['lot'], revision)))
            self.candidates.sort(key=lambda row: (row['name'].lower(), row['stock_code']))
            self.proof = createToken(extra=self.signature())
            self.csrf = createToken()
        return self.template()

    def submit(self):
        form = self.request.form
        token = inv.clean(form.get('proof', ''), True, 128)
        inv.require(AuthenticatorView(self.context, {
            '_authenticator': str(token)
        }).verify(extra=self.signature()), 'Formulaire périmé. Actualisez la page.')
        raw = inv.clean(form.get('number', ''), True, 12)
        inv.require(raw.isdecimal() and all(ord(char) < 128 for char in raw),
                    'Identifiant invalide.')
        number = int(raw)
        actor = to_text(getSecurityManager().getUser().getId())
        now = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        if form.get('operation') == 'link':
            history = inv.link_reagent(self.history, self.store, number,
                                       form.get('used_on', ''), self.today, actor, now)
        elif form.get('operation') == 'revoke':
            history = inv.revoke_reagent(self.history, number,
                                         form.get('reason', ''), actor, now)
        else:
            raise inv.Refused('Opération inconnue.')
        from .excel_log import record
        record(u'Réactifs', api.get_uid(self.context),
               u'Association' if form.get('operation') == 'link' else u'Révocation',
               {}, history[-1], form.get('reason', ''), u'SENAITE')
        setattr(aq_base(self.context), ATTRIBUTE, history)
        IStatusMessage(self.request).addStatusMessage(
            'Association historisée. Aucun mouvement de stock.', type='info')
