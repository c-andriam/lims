# -*- coding: utf-8 -*-
"""Portal-scoped append-only events. Withdrawals retain the original event."""
import datetime
import json
import uuid
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile

from AccessControl import getSecurityManager, Unauthorized
from BTrees.OOBTree import OOBTree
from Products.Five.browser import BrowserView
from bika.lims import api
from plone.protect import CheckAuthenticator, createToken
from zope.annotation.interfaces import IAnnotations

from ..compat import to_text

LOG = 'trimeta.excel.events.v1'
REMOVED = 'trimeta.excel.withdrawals.v1'


def admin():
    roles = set(getSecurityManager().getUser().getRolesInContext(api.get_portal()))
    return 'Manager' in roles and not roles.intersection({'Client', 'ClientGuest', 'Anonymous'})


def record(kind, target, action, before, after, reason=u'', source=u'Excel'):
    annotations = IAnnotations(api.get_portal())
    if LOG not in annotations:
        annotations[LOG] = OOBTree()
    stamp = datetime.datetime.utcnow().isoformat()
    key = stamp + '-' + uuid.uuid4().hex
    actor = to_text(getSecurityManager().getUser().getId())
    def dump(value):
        return json.dumps(value, ensure_ascii=True, default=to_text, sort_keys=True)
    annotations[LOG][key] = dict(actor=actor, date=stamp, kind=kind, target=to_text(target),
                                 action=action, before=dump(before), after=dump(after),
                                 reason=reason, source=source)
    return key


def withdraw(key, reason):
    if not admin():
        raise Unauthorized()
    annotations = IAnnotations(api.get_portal())
    item = annotations.get(LOG, {}).get(key)
    reason = to_text(reason).strip()
    if not item or item['kind'] == 'journal' or item['action'] in (u'Archivage', u'Suppression') or not 1 <= len(reason) <= 512:
        raise ValueError()
    if REMOVED not in annotations:
        annotations[REMOVED] = OOBTree()
    removed = annotations[REMOVED]
    if not removed.insert(key, True):
        raise ValueError()
    record('journal', key, u'Archivage de la trace', dict(actor=item['actor'], target=item['target'],
           kind=item['kind'], date=item['date']), {}, reason, u'Administration')



KINDS = {'stock': u'Stock', 'supply': u'Consommables', 'equipment': u'Matériel',
         'places': u'Emplacements', 'audit': u'Audits', 'corrective': u'Actions correctives',
         'list_clientsfolder': u'Clients', 'Client': u'Clients', 'Contact': u'Contacts',
         'contacts': u'Contacts', 'AnalysisRequest': u'Échantillons', 'samples': u'Échantillons',
         'Analysis': u'Analyses', 'analyses': u'Analyses', 'batches': u'Séries', 'Batch': u'Séries',
         'repetitions': u'Répétitions', 'journal': u'Journal', 'reference': u'Référentiels',
         'Worksheet': u'Feuilles de travail', 'Instrument': u'Instruments'}
FIELDS = {'Name': u'Nom', 'ClientID': u'Identifiant client', 'EmailAddress': u'Adresse mail',
          'Phone': u'Téléphone', 'TaxNumber': u'Numéro fiscal', 'Firstname': u'Prénom',
          'Surname': u'Nom', 'date': u'Date', 'actor': u'Auteur', 'name': u'Nom',
          'title': u'Titre', 'description': u'Description', 'state': u'État', 'id': u'Identifiant',
          'balance': u'Disponible', 'level': u'Criticité', 'place': u'Emplacement',
          'condition': u'État', 'unit': u'Unité', 'supplier': u'Fournisseur',
          'reason': u'Motif', 'target': u'Objet', 'kind': u'Rubrique', 'path': u'Chemin',
          'Result': u'Résultat', 'SampleCode': u'Code échantillon', 'category': u'Catégorie'}


def details(item):
    def fields(key):
        data = json.loads(item[key])
        return data if isinstance(data, dict) else {u'Valeur': data}
    before, after = fields('before'), fields('after')
    return [dict(label=FIELDS.get(k, k), old=to_text(before.get(k)) or u'—',
                 new=to_text(after.get(k)) or u'—') for k in sorted(set(before) | set(after))
            if before.get(k) != after.get(k)]


class Journal(BrowserView):
    template = ViewPageTemplateFile(str('templates/operations.pt'))

    def __call__(self):
        if not admin():
            raise Unauthorized()
        req = self.request
        res = req.response
        res.setHeader('Cache-Control', 'private, no-store')
        self.url = self.context.absolute_url() + '/@@trimeta-excel-log'
        if req.get('REQUEST_METHOD') == 'POST':
            CheckAuthenticator(req)
            try:
                withdraw(str(req.form.get('entry', '')), req.form.get('reason', ''))
            except (ValueError, UnicodeError):
                res.setStatus(400)
                return u'Entrée indisponible ou motif invalide.'.encode('utf-8')
            return res.redirect(self.url, status=303)
        if req.get('REQUEST_METHOD') != 'GET':
            raise Unauthorized()
        annotations = IAnnotations(self.context)
        log = annotations.get(LOG, OOBTree())
        removed = annotations.get(REMOVED, {})
        self.archives = req.form.get('archives') == '1'
        self.query = to_text(req.form.get('q', '')).strip()[:128]
        self.start = to_text(req.form.get('start', ''))[:10]
        self.end = to_text(req.form.get('end', ''))[:10]
        self.source = to_text(req.form.get('source', ''))
        self.sources = [u'Excel', u'SENAITE', u'Administration']
        self.total, self.removed = len(log), len(removed)
        raw = to_text(req.form.get('page', '1'))
        self.page = max(1, int(raw)) if raw.isdecimal() and len(raw) < 7 else 1
        offset = (self.page-1)*30
        self.rows = []
        self.more = False
        for key in reversed(log.keys()):
            if not self.archives and key in removed:
                continue
            if self.end and key[:10] > self.end:
                continue
            if self.start and key[:10] < self.start:
                break
            item = log[key]
            origin = item.get('source', u'Excel')
            if self.source and self.source != origin:
                continue
            kind = KINDS.get(item['kind'], item['kind'])
            if self.query and self.query.lower() not in u' '.join(
                    [to_text(x) for x in (kind, item['actor'], item['target'], item['action'],
                                          item['reason'], json.loads(item['before']), json.loads(item['after']))]).lower():
                continue
            if offset:
                offset -= 1
                continue
            if len(self.rows) == 30:
                self.more = True
                break
            stamp = item['date']
            self.rows.append(dict(key=key, stamp=stamp[8:10]+'/'+stamp[5:7]+'/'+stamp[:4]+' '+stamp[11:19],
                                  actor=item['actor'], kind=kind, target=item['target'], source=origin,
                                  action=item['action'], reason=item['reason'], changes=details(item),
                                  archived=key in removed, removable=key not in removed and item['kind'] != 'journal' and item['action'] not in (u'Archivage', u'Suppression')))
        return self.template()
