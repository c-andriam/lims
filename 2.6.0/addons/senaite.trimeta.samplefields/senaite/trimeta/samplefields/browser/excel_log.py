# -*- coding: utf-8 -*-
"""Portal-scoped append-only events. Withdrawals retain the original event."""
import datetime
import json
import uuid
import transaction
from . import journal_display as display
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
    tx = transaction.get()
    if not hasattr(tx, '_trimeta_operation_id'):
        tx._trimeta_operation_id = uuid.uuid4().hex
    annotations[LOG][key] = dict(actor=actor, date=stamp, kind=kind, target=to_text(target),
                                 action=action, before=dump(before), after=dump(after),
                                 reason=reason, source=source, operation_id=tx._trimeta_operation_id)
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



KINDS = {'ARReport': u'Certificats', 'LabContact': u'Contacts du laboratoire',
         'LabContacts': u'Contacts du laboratoire', 'InstrumentMaintenanceTask': u'Interventions',
         'SampleType': u'Types d’échantillons', 'AnalysisService': u'Services d’analyse',
         'AnalysisProfile': u'Profils d’analyse', 'SamplePoint': u'Points de prélèvement',
         'stock': u'Stock', 'supply': u'Consommables', 'equipment': u'Matériel',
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


FIELDS.update({
    'Unit': u'Unité', 'Designation': u'Désignation', 'CodeArticle': u'Code article',
    'ClientSampleID': u'Identifiant client', 'ClientAssignedSampleCode': u'Code échantillon client',
    'SampleCondition': u'Condition de l’échantillon', 'PackagingCondition': u'État de l’emballage',
    'Aroma': u'Arôme', 'Color': u'Couleur', 'Texture': u'Texture', 'Origin': u'Provenance',
    'AnalysisSheetNumber': u'Fiche d’analyse', 'AnalysisRemarkType': u'Type d’analyse',
    'AnalysisRemarkDetail': u'Détail de l’analyse', 'NokRemarks': u'Actions correctives',
    'ExtractionDate': u'Début d’extraction', 'ExtractionEndDate': u'Fin d’extraction',
    'C4C5AssayDate': u'Dosage C4 ou C5', 'C4C5Conformity': u'Conformité C4 ou C5',
    'HPLCGeneralCheck': u'Allure générale HPLC', 'HPLCBlankCheck': u'Blanc HPLC',
    'ColumnSerialNumber': u'N° de série de la colonne', 'LampSerialNumber': u'N° de série de la lampe',
    'FinalValidator': u'Validation finale', 'TechnicalValidator': u'Validation technique',
    'TransmissionMode': u'Mode de transmission', 'TransmittedReportVersion': u'Version transmise',
    'revision': u'Révision', 'approval': u'Approbation', 'code': u'Code', 'lot': u'Lot',
    'minimum': u'Seuil', 'initial': u'Stock initial', 'used': u'Consommation',
    'received': u'Entrées', 'retired': u'Rebut', 'adjusted': u'Écart', 'updated_by': u'Modifié par',
    'updated_at': u'Modification (UTC)', 'created_at': u'Création (UTC)', 'created_by': u'Créé par'})
for prefix, name in [('Extraction', u'Extraction'), ('FiltrationDilution', u'Filtration et dilution'),
                     ('HPLC', u'HPLC'), ('Moisture', u'Humidité'), ('WaterActivity', u'Activité de l’eau'),
                     ('Transmission', u'Transmission'), ('Ethanol', u'Éthanol'), ('Acetonitrile', u'Acétonitrile'),
                     ('Isopropanol', u'Isopropanol'), ('HPLCWater', u'Eau HPLC'), ('Balance', u'Balance'),
                     ('AWMeter', u'AW-mètre'), ('DesiccatorTemp', u'Température des dessiccateurs'),
                     ('DesiccatorWeight', u'Poids des dessiccateurs'), ('Smartcal', u'Smartcal'),
                     ('Pipettes', u'Pipettes'), ('ExtractorTemp', u'Température des extracteurs')]:
    for suffix, label in [('Operator', u'opérateur'), ('Date', u'date'), ('Count', u'nombre'),
                          ('Lot', u'lot'), ('ManufactureDate', u'fabrication'), ('ExpiryDate', u'péremption'),
                          ('CheckDate', u'vérification'), ('Conformity', u'conformité')]:
        FIELDS.setdefault(prefix + suffix, name + u' · ' + label)


def fields(item, key):
    data = json.loads(item[key])
    return data if isinstance(data, dict) else {u'Valeur': data}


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
        self.technical = req.form.get('technical') == '1' or self.archives
        projection = display.Display()
        portal = to_text(api.get_portal().absolute_url())
        query = display.normalized(self.query)
        for key in reversed(log.keys()):
            if not self.archives and key in removed:
                continue
            day = display.local_iso(key[:19])[:10]
            if self.end and day > self.end:
                continue
            if self.start and day < self.start:
                break
            item = log[key]
            origin = item.get('source', u'Excel')
            if self.source and self.source != origin:
                continue
            kind = KINDS.get(item['kind'], item['kind'])
            before, after = fields(item, 'before'), fields(item, 'after')
            delta = display.changes(before, after, FIELDS)
            technical = (not delta and item['action'] == u'Modification'
                         and not item['reason'] and origin == u'SENAITE')
            if technical and not self.technical:
                continue
            if not query and offset:
                offset -= 1
                continue
            ref = projection.reference(item, after or before, portal)
            actor = projection.person(item['actor'])
            action = display.operation(item, ref['edition'])
            summary = display.summary(delta, ref['edition'])
            operation_id = item.get('operation_id', '')
            if query:
                values = list(ref.values()) + [kind, item["kind"], actor, action, summary, key, operation_id,
                           item['actor'], item['target'], item['action'], item['reason'],
                           json.dumps([before, after], ensure_ascii=False)]
                values.extend(row['label'] for row in delta)
                if query not in display.normalized(u' '.join(map(to_text, values))):
                    continue
            if offset:
                offset -= 1
                continue
            if len(self.rows) == 30:
                self.more = True
                break
            self.rows.append(dict(ref, key=key, stamp=display.local_date(item['date']),
                utc=item['date'], actor=actor, login=item['actor'], kind=kind, target=item['target'],
                source=origin, action=action, raw_action=item['action'], raw_kind=item['kind'],
                certificate=display.certificate_details(item, ref, actor),
                reason=item['reason'], changes=delta, summary=summary, operation_id=operation_id,
                before=json.dumps(json.loads(item['before']), ensure_ascii=False, indent=2, sort_keys=True),
                after=json.dumps(json.loads(item['after']), ensure_ascii=False, indent=2, sort_keys=True),
                archived=key in removed,
                removable=key not in removed and item['kind'] != 'journal'
                and item['action'] not in (u'Archivage', u'Suppression')))
        return self.template()
