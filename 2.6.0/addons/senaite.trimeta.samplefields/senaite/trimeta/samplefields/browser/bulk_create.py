# -*- coding: utf-8 -*-
"""Explicit create-only templates. Never apply arbitrary workbook fields."""
import datetime
import hashlib
import json
import re
import uuid

import transaction
from AccessControl import getSecurityManager, Unauthorized
from DateTime import DateTime
from Products.Five.browser import BrowserView
from Products.statusmessages.interfaces import IStatusMessage
from bika.lims import api
from plone.protect import CheckAuthenticator, createToken
from plone.protect.authenticator import AuthenticatorView
from senaite.core import permissions
from senaite.core.permissions import AddBatch, AddClient, AddAnalysisRequest
from zope.annotation.interfaces import IAnnotations

from .. import inventory as inv
from ..compat import string_types, to_text
from . import audit as audits, corrective as actions
from .inventory import access, fresh, post_entry, STORE
from .sample_book import check, Invalid, MAX_BYTES, MAX_ROWS, read_book, write_book
from .sample_excel import STAFF
from .excel_log import record as log_change, admin

HISTORY = 'trimeta.excel.creation.v1'
KINDS = {
    'batches': ('Batch', AddBatch, ('BatchFolder', 'Client')),
    'list_clientsfolder': ('Client', AddClient, ('ClientFolder',)),
    'contacts': ('Contact', 'Add portal content', ('Client',)),
}
REFERENCES = {
    'BatchLabels': 'BatchLabel', 'SampleConditions': 'SampleCondition',
    'InstrumentTypes': 'InstrumentType', 'InstrumentLocations': 'InstrumentLocation',
    'SamplingDeviations': 'SamplingDeviation', 'SampleMatrices': 'SampleMatrix',
    'AttachmentTypes': 'AttachmentType', 'ContainerTypes': 'ContainerType',
    'Manufacturers': 'Manufacturer', 'SubGroups': 'SubGroup',
    'StorageLocations': 'StorageLocation', 'SampleTypes': 'SampleType',
    'SamplePoints': 'SamplePoint', 'AnalysisCategories': 'AnalysisCategory',
}
SETUP_LINKS = dict(sample_matrix='SampleMatrix', container_type='ContainerType',
                   department='Department', sample_types='SampleType')
YES_NO = {u'Non': False, u'Oui': True}
STOCK = ('supply', 'equipment', 'places')
COMMON = [('code', u'Code'), ('name', u'Désignation'), ('category', u'Type'),
          ('condition', u'État'), ('place', u'Emplacement'), ('unit', u'Unité'),
          ('amount', u'Quantité initiale'), ('level', u'Criticité'),
          ('lot', u'Lot / série'), ('supplier', u'Fournisseur'),
          ('pack', u'Conditionnement'), ('minimum', u'Seuil'),
          ('acquired', u'Acquisition (AAAA-MM-JJ)'), ('expiry', u'Péremption (AAAA-MM-JJ)'),
          ('note', u'Observation')]
SCHEMAS = {
    'audit': ([('date', u'Date (AAAA-MM-JJ)'), ('auditor', u'Auditeur'),
               ('audited', u'Audité'), ('observation', u'Observation'),
               ('finding', u'Constat'), ('recommendation', u'Recommandation'),
               ('next_date', u'Prochain audit (AAAA-MM-JJ)')], 3),
    'corrective': ([('title', u'Action'), ('responsible', u'Responsable'),
                    ('start', u'Début (AAAA-MM-JJ)'), ('due', u'Échéance (AAAA-MM-JJ)'),
                    ('progress', u'Avancement (0–100)'), ('evidence', u'Justification')], 5),
    'batches': ([('title', u'Titre'), ('description', u'Description'),
                 ('BatchDate', u'Date (AAAA-MM-JJ)'), ('ClientBatchID', u'ID du lot du client'),
                 ('BatchLabels', u'Libellés du lot (;)')], 0),
    'contacts': ([('Firstname', u'Prénom'), ('Surname', u'Nom'), ('EmailAddress', u'Adresse mail'),
                  ('BusinessPhone', u'Téléphone professionnel'), ('MobilePhone', u'Mobile'),
                  ('BusinessFax', u'Fax'), ('JobTitle', u'Fonction')], 2),
    'list_clientsfolder': ([('Name', u'Nom'), ('ClientID', u'Identifiant client'),
                            ('EmailAddress', u'Adresse mail'), ('Phone', u'Téléphone'),
                            ('Fax', u'Fax'), ('TaxNumber', u'Numéro fiscal')], 2),
    'places': ([('place', u'Emplacement'), ('occupancy', u'Occupation'), ('note', u'Observation')], 2),
    'supply': (COMMON + [('manufactured', u'Fabrication (AAAA-MM-JJ)')], 8),
    'equipment': (COMMON + list(inv.EQUIPMENT_FIELDS), 8),
}
SAMPLE = [('Client', u'Client'), ('Contact', u'Contact'), ('SampleType', u'Type'),
          ('DateSampled', u'Prélèvement (AAAA-MM-JJ HH:MM)'), ('Analyses', u'Analyses (; )'),
          ('SampleCode', u'Code échantillon'), ('CodeArticle', u'Code article'),
          ('Designation', u'Désignation'), ('ReceptionWeight', u'Poids reçu'),
          ('QuantityReceived', u'Quantité reçue'), ('QuantityUnderAnalysis', u'Quantité analysée'),
          ('TechSampleWeight', u'Poids technique'), ('ReceptionTemperature', u'Température'),
          ('SampleCondition', u'État échantillon'), ('PackagingCondition', u'Conditionnement'),
          ('Origin', u'Provenance'), ('SupplierCustomerDetail', u'Fournisseur / client'),
          ('Receptionist', u'Réceptionniste'), ('Contract', u'Contrat'),
          ('EntryVoucher', u'Bon d’entrée'), ('AnalysisSheetNumber', u'Fiche d’analyse'),
          ('DateReceived', u'Réception (AAAA-MM-JJ HH:MM)'),
          ('ClientSampleID', u'Lot client'), ('ClientOrderNumber', u'Commande client')]
OPTIONAL_SAMPLE = [
    ('ClientAssignedSampleCode', u'Code échantillon du client'),
    ('SamplePoint', u'Point de prélèvement'),
    ('AnalysisStart', u'Début analyse (AAAA-MM-JJ HH:MM)'),
    ('AnalysisEnd', u'Fin analyse (AAAA-MM-JJ HH:MM)'),
    ('AnalysisPreparer', u'Préparateurs (;)'), ('PodLength', u'Longueur de gousse (cm)'),
    ('AromaDevelopment', u'Développement aromatique'), ('Aroma', u'Arôme'),
    ('Color', u'Couleur'), ('Texture', u'Texture')]
MULTI_REFS = ('Analyses', 'AnalysisPreparer')
REFS = dict(SamplePoint='SamplePoint', AnalysisPreparer='LabContact', BatchLabels='BatchLabel', Client='Client', Contact='Contact', SampleType='SampleType',
            Receptionist='LabContact', Analyses='AnalysisService')


def available(context):
    manager = getSecurityManager()
    roles = set(manager.getUser().getRolesInContext(context))
    if not (STAFF | {'StockManager'}).intersection(roles) or roles.intersection(
            {'Client', 'ClientGuest', 'RegulatoryInspector', 'Anonymous'}):
        return []
    if not manager.checkPermission('View', context):
        return []
    site = api.get_portal()
    kind = api.get_portal_type(context)
    result = [key for key, (typename, permission, containers) in KINDS.items()
              if kind in containers and manager.checkPermission(permission, context)
              and api.get_tool('portal_types').getTypeInfo(typename).isConstructionAllowed(context)]
    if kind == 'Analysis':
        from .repetitions import can_edit
        if can_edit(context, context.REQUEST):
            result.append('repetitions')
    if kind in REFERENCES:
        typename = REFERENCES[kind]
        permission = getattr(permissions, 'Add' + typename, None)
        fti = api.get_tool('portal_types').getTypeInfo(typename)
        if permission and fti and manager.checkPermission(permission, context) and fti.isConstructionAllowed(context):
            result.append('reference')
    if context == site and audits.access(site) == 'manage':
        result.extend(('audit', 'corrective'))
    if context == site and access(site) == 'manage':
        result.extend(STOCK)
    reception = (context == site or kind in ('Samples', 'Client') or
                 (kind == 'Batch' and api.get_workflow_status_of(context) == 'open'))
    if reception and manager.checkPermission(
            AddAnalysisRequest, context):
        result.append('samples')
    return result


def schema(context, key):
    if key == 'repetitions':
        return [('index', u'Répétition'), ('value', u'Valeur')], {'value'}
    if key == 'reference':
        typename = REFERENCES[api.get_portal_type(context)]
        cols = [('title', u'Nom')]
        if typename != 'BatchLabel':
            cols.append(('description', u'Description'))
        if typename == 'SampleType':
            cols.extend([('prefix', u'Préfixe'), ('min_volume', u'Volume minimum avec unité'),
                         ('retention_period', u'Conservation (minutes)'),
                         ('hazardous', u'Dangereux'), ('sample_matrix', u'Matrice'),
                         ('container_type', u'Type de contenant')])
            return cols, {'title', 'prefix', 'min_volume', 'retention_period', 'hazardous'}
        if typename == 'SamplePoint':
            cols.extend([('elevation', u'Altitude'), ('sampling_frequency', u'Fréquence (minutes)'),
                         ('sample_types', u'Types d’échantillon (;)'), ('composite', u'Composite')])
        if typename == 'AnalysisCategory':
            cols.extend([('department', u'Département'), ('comments', u'Commentaires'),
                         ('sort_key', u'Ordre de tri')])
            return cols, {'title', 'department'}
        if typename == 'SubGroup':
            cols.append(('sort_key', u'Ordre de tri'))
        if typename == 'StorageLocation':
            cols.extend([('site_title', u'Site'), ('site_code', u'Code site'),
                         ('site_description', u'Description du site'),
                         ('location_title', u'Emplacement'), ('location_code', u'Code emplacement'),
                         ('location_description', u'Description emplacement')])
        return cols, {'title'}
    if key == 'samples':
        from .sample_submit import TrimetaSampleSubmitView
        view = TrimetaSampleSubmitView(context, context.REQUEST)
        required = {f.getName() for f in view.get_ar_fields() if f.required}
        required.update(('Client', 'Contact', 'SampleType'))
        if view.analyses_required():
            required.add('Analyses')
        else:
            required.discard('Analyses')
        sample = view.get_ar()
        optional_names = dict(OPTIONAL_SAMPLE)
        editable = {field.getName() for field in view.get_fields_with_visibility('edit')
                    if field.getName() in optional_names and field.checkPermission('edit', sample)}
        columns = SAMPLE + [(name, label) for name, label in OPTIONAL_SAMPLE if name in editable]
        check(required.issubset(dict(columns)), u'Champs spécifiques : utiliser la réception manuelle.')
        return columns, required
    cols, size = SCHEMAS[key]
    if key == 'batches' and api.get_portal_type(context) == 'BatchFolder':
        cols = cols + [('Client', u'Client')]
    return cols, set(k for k, label in cols[:size])


def options(context, key, name):
    if key == 'reference':
        if name in ('hazardous', 'composite'):
            return sorted(YES_NO)
        if name in SETUP_LINKS:
            from .sample_excel import reference_options
            return reference_options(SETUP_LINKS[name], context)
        return []
    if key in STOCK:
        store = IAnnotations(context).get(STORE) or fresh()
        group = key if name == 'category' else name
        if group in inv.DEFAULTS:
            return list(store['lists'].get(group, inv.DEFAULTS[group]))
        if name == 'level':
            return [inv.LEVELS[k] for k in sorted(inv.LEVELS)]
        if name == 'test_status':
            return list(inv.TEST_STATES)
        if name == 'place' and key != 'places':
            store = IAnnotations(context).get(STORE) or fresh()
            return sorted(r['name'] for r in store['places'].values()
                          if r['occupancy'] not in ('Plein', 'Indisponible'))
        return []
    if name not in REFS:
        return []
    from .sample_excel import reference_options
    if key == 'samples' and api.get_portal_type(context) == 'Batch' and context.getClient():
        context = context.getClient()
    return reference_options(REFS[name], context)


def sample_labels(context, name):
    """Resolve display names only against live, readable catalog entries."""
    labels = {}
    for value in options(context, 'samples', name):
        title, uid = value[:-1].rsplit(u' [', 1)
        title = title.strip()
        if title:
            labels.setdefault(title, []).append(uid)
    result = {}
    for title, ids in labels.items():
        for uid in ids:
            label = title
            if len(ids) > 1:
                obj = reference(uid, name)
                label += u' (' + to_text(obj.getId()) + u')'
            check(label not in result, u'Libellé ambigu : ' + label)
            result[label] = uid
    return result


def reference(text, name, mapping=REFS):
    uid = text.rsplit('[', 1)[-1].rstrip(']')
    check(re.match(r'^[a-fA-F0-9]{32}\Z', uid), u'Référence incorrecte : ' + name)
    obj = api.get_object_by_uid(str(uid), None)
    check(obj is not None and api.get_portal_type(obj) == mapping[name] and
          getSecurityManager().checkPermission('View', obj) and api.is_active(obj),
          u'Référence indisponible : ' + name)
    check(text == uid or text == u'%s [%s]' % (to_text(api.get_title(obj)).replace(';', ','), uid),
          u'Libellé modifié : ' + name)
    return obj


def parent_id(context):
    parent = audits.audit.audit_id(context.REQUEST.form.get('audit_id', ''))
    store = IAnnotations(context).get(audits.STORE)
    check(store and parent in store['items'] and not store['items'][parent].get('closure'),
          u'Audit absent ou clôturé.')
    return parent


def proof(context, key, headers, nonce):
    if key == 'repetitions':
        from .repetitions import revision
        key += '-' + revision(context)
    if key == 'corrective':
        key += '-' + parent_id(context)
    payload = json.dumps([context.absolute_url(), key, headers, nonce], ensure_ascii=True)
    return 'trimeta-create-' + hashlib.sha256(payload.encode('ascii')).hexdigest()


def check_sample_lists(columns, required, lists):
    missing = [label for j, (name, label) in enumerate(columns, 1)
               if name in REFS and name in required and not lists.get(j)]
    check(not missing, u'Aucun choix accessible pour ' + u', '.join(missing) +
          u'. Vérifiez les fiches actives et vos droits, puis relancez l’export.')


def check_sample_cells(rows, columns, required):
    """Group equal gaps without overflowing Plone's status-message cookie."""
    from openpyxl.utils import get_column_letter
    groups = {}
    for line, row in enumerate(rows[2:], 3):
        if not any(value.strip() for value in row):
            continue
        for j, (name, label) in enumerate(columns):
            if name in required and not row[j].strip():
                groups.setdefault(j, []).append(line)
    if not groups:
        return
    details = []
    for j, lines in sorted(groups.items()):
        spans = []
        start = end = lines[0]
        for number in lines[1:] + [None]:
            if number == end + 1:
                end = number
                continue
            spans.append(str(start) if start == end else u'%d–%d' % (start, end))
            start = end = number
        details.append(u'%s (%s), ligne%s %s' % (
            columns[j][1].split(' (')[0], get_column_letter(j + 1),
            's' if len(lines) > 1 else '', ', '.join(spans)))
    raise Invalid(u'Champs obligatoires à compléter. ' + u' / '.join(details))


def template(context, key, columns, required):
    nonce = uuid.uuid4().hex
    labels = [label + (u' *' if name in required else u'') for name, label in columns]
    token = createToken(extra=proof(context, key, labels, nonce))
    # Keep the version and nonce in a single cell for one-column vocabularies.
    header = [token + ':' + nonce] + [''] * (len(labels)-1)
    mask = list(range(1, len(labels)+1))
    blue = [j for j, (name, label) in enumerate(columns, 1) if name in required]
    if key == 'repetitions':
        from ..repetitions import KEYWORD
        values = {field['keyword']: to_text(field.get('value', ''))
                  for field in context.getInterimFields() if KEYWORD.match(field.get('keyword', ''))}
        check(all(int(k[1:]) <= MAX_ROWS for k in values), u'Plus de 50 répétitions : saisie manuelle.')
        rows = [[u'R%d' % n, values.get('R%d' % n, u'')] for n in range(1, MAX_ROWS+1)]
        return write_book([header, labels] + rows, [[2]]*MAX_ROWS, required=[[2]]*MAX_ROWS)
    lists, extensible = {}, set()
    if key == 'samples':
        from .sample_excel import sample_choices
        from .sample_submit import TrimetaSampleSubmitView
        sample = TrimetaSampleSubmitView(context, context.REQUEST).get_ar()
    for j, (name, label) in enumerate(columns, 1):
        if key == 'samples' and name not in REFS:
            values, other = sample_choices(sample.getField(name), sample)
            if other:
                extensible.add(j)
        elif key == 'samples':
            values = sorted(sample_labels(context, name), key=lambda item: item.lower())
        else:
            values = options(context, key, name)
        if values:
            lists[j] = values
            if (key in STOCK and (name in inv.DEFAULTS or name == 'category') or
                    name in MULTI_REFS + ('BatchLabels', 'sample_types')):
                extensible.add(j)
    if key == 'samples':
        check_sample_lists(columns, required, lists)
    if key != 'samples':
        from .excel_rows import snapshot, signature, page_number, IDENTITY
        page = page_number(context.REQUEST.form.get('excel_page', '1'))
        source = snapshot(context, key, columns, page)
        from .excel_rows import ARCHIVE
        if admin():
            labels.append(ARCHIVE)
        labels.append(IDENTITY)
        token = createToken(extra=proof(context, key, signature(labels, page, source), nonce))
        header = [token + ':' + nonce, str(page)] + [''] * (len(labels)-2)
        rows, masks, required_rows = [], [], []
        for uid, obj, values, locked in source:
            rows.append(values + ([''] if admin() else []) + [uid])
            masks.append([j for j in mask if columns[j-1][0] not in locked])
            if admin():
                masks[-1].append(len(labels)-1)
            required_rows.append([j for j in blue if j in masks[-1]])
        while len(rows) < MAX_ROWS:
            rows.append([''] * len(labels))
            masks.append(mask)
            required_rows.append(blue)
        rules = {(i, j): options for j, options in lists.items()
                 for i, allowed in enumerate(masks, 3) if j in allowed}
        return write_book([header, labels] + rows, masks, required=required_rows,
                          choices=rules, extensible={k for k in rules if k[1] in extensible})
    return write_book([header, labels] + [[''] * len(labels) for _ in range(MAX_ROWS)],
                      [mask]*MAX_ROWS, required=[blue]*MAX_ROWS, choices=lists, extensible=extensible)


def parse(context, key, columns, required, data, sample_rows=None):
    mail_columns = {j for j, (name, _) in enumerate(columns, 1) if name == 'EmailAddress'}
    rows = (sample_rows if key == 'samples' and sample_rows is not None else
            read_book(data, choices=True, mail_columns=mail_columns))
    labels = [label + (u' *' if name in required else u'') for name, label in columns]
    token, _, nonce = rows[0][0].partition(':')
    source, signed = [], labels
    mixed = key not in ('samples', 'repetitions')
    if mixed:
        from .excel_rows import snapshot, signature, page_number, IDENTITY
        from .excel_rows import ARCHIVE
        if admin():
            labels.append(ARCHIVE)
        labels.append(IDENTITY)
        check(len(rows[0]) == len(labels) and len(rows) >= 3)
        page = page_number(rows[0][1])
        source = snapshot(context, key, columns, page)
        signed = signature(labels, page, source)
        check(len(rows) >= len(source)+2, u'Lignes manquantes. Réexporter.')
    check(rows[1] == labels and not any(rows[0][2 if mixed else 1:])
          and re.match(r'^[a-f0-9]{32}\Z', nonce) and re.match(r'^[a-f0-9]{40}\Z', token))
    auth = AuthenticatorView(context, {'_authenticator': str(token)})
    check(auth.verify(extra=proof(context, key, signed, nonce)), u'Gabarit périmé ou modifié. Réexporter.')
    if key == 'repetitions':
        check([row[0] for row in rows[2:]] == ['R%d' % n for n in range(1, MAX_ROWS+1)])
        values = [row[1].strip() for row in rows[2:]]
        while values and not values[-1]:
            values.pop()
        from ..repetitions import KEYWORD, normalize_values
        check(all(int(f['keyword'][1:]) <= len(values) for f in context.getInterimFields()
                  if KEYWORD.match(f.get('keyword', ''))), u'Suppression de répétitions interdite.')
        try:
            return nonce, normalize_values(values)
        except ValueError as exc:
            raise Invalid(to_text(exc.args[0]))
    if key == 'samples':
        check_sample_cells(rows, columns, required)
    catalogs = {}
    records = []
    for line, row in enumerate(rows[2:], 3):
        original = source[line-3] if line-3 < len(source) else None
        if mixed:
            check(row[-1] == (original[0] if original else u''), u'Ligne %d : référence modifiée.' % line)
            row = row[:-1]
            if admin():
                reason, row = row[-1].strip(), row[:-1]
                if reason:
                    check(original and original[2] == row and len(reason) <= 512,
                          u'Ligne %d : archiver sans modifier les autres champs.' % line)
                    records.append((line, {'_original': original, '_changes': {}, '_archive': reason}))
                    continue
        if original and row == original[2]:
            continue
        if not original and not any(v.strip() for v in row):
            continue
        record = {}
        for col, ((name, label), raw) in enumerate(zip(columns, row)):
            if original and raw == original[2][col]:
                continue
            check(not original or name not in original[3], u'Ligne %d : champ protégé.' % line)
            value = raw.strip()
            check(value or name not in required, u'Ligne %d, %s obligatoire.' % (line, label))
            check(len(value) <= 2048 and not value.startswith(('=', '@')) and
                  '<' not in value and '>' not in value, u'Ligne %d, %s invalide.' % (line, label))
            if key == 'samples' and value and name in REFS:
                if name not in catalogs:
                    catalogs[name] = sample_labels(context, name)
                choices = catalogs[name]
                parts = value.split(';') if name in MULTI_REFS else [value]
                resolved = []
                for part in parts:
                    part = part.strip()
                    uid = choices.get(part)
                    if not uid and re.search(r'(?:^| \[)[a-fA-F0-9]{32}\]?\Z', part):
                        uid = api.get_uid(reference(part, name))
                        check(uid in choices.values(), u'Référence hors contexte.')
                    check(uid, u'Ligne %d, %s : choix absent ou ambigu. Vérifier le catalogue et réexporter.' %
                          (line, label))
                    resolved.append(uid)
                value = u';'.join(resolved)
            if value or original:
                record[name] = value
        if original:
            record = {'_original': original, '_changes': record}
        records.append((line, record))
    check(records, u'Aucune modification ni nouvelle ligne.')
    created = [r for _, r in records if '_original' not in r]
    check(len({tuple(sorted(r.items())) for r in created}) == len(created),
          u'Lignes identiques dans le classeur.')
    return nonce, records


def create_samples(context, request, records):
    from .sample_submit import TrimetaSampleSubmitView
    from senaite.core.catalog import SAMPLE_CATALOG

    class Submit(TrimetaSampleSubmitView):
        def get_records(self):
            return [dict(row) for row in planned]

        def handle_redirect(self, uids, message):
            for uid, row in zip(uids, planned):
                if row.get('Batch'):
                    saved = api.get_object_by_uid(uid)
                    check(saved.getBatch() and api.get_uid(saved.getBatch()) == row['Batch'],
                          u'Série non enregistrée. Import annulé.')
                log_change('samples', uid, u'Création', {}, row)
            return {'created': len(uids)}

    planned, codes = [], set()
    catalog = api.get_tool(SAMPLE_CATALOG)
    manager = getSecurityManager()
    for line, source in records:
        row = dict(source)
        code = row.get('SampleCode')
        check(code and code.lower() not in codes and 'getSampleCode' in catalog.indexes()
              and not catalog.unrestrictedSearchResults(getSampleCode=code),
              u'Ligne %d : code échantillon indisponible.' % line)
        codes.add(code.lower())
        client = reference(row['Client'], 'Client')
        if (not manager.checkPermission(AddAnalysisRequest, client) or
                (api.get_portal_type(context) == 'Client' and api.get_uid(context) != api.get_uid(client))):
            raise Unauthorized('Sample creation denied')
        if api.get_portal_type(context) == 'Batch':
            owner = context.getClient()
            check(api.get_workflow_status_of(context) == 'open' and
                  (not owner or api.get_uid(owner) == api.get_uid(client)),
                  u'Ligne %d : série fermée ou client incompatible.' % line)
            row['Batch'] = api.get_uid(context)
        previous = None
        for name, label in (('DateSampled', u'prélèvement'), ('DateReceived', u'réception'),
                            ('AnalysisStart', u'début d’analyse'), ('AnalysisEnd', u'fin d’analyse')):
            if not row.get(name):
                continue
            if name == 'AnalysisEnd':
                check(row.get('AnalysisStart'), u'Ligne %d : début d’analyse manquant.' % line)
            try:
                stamp = datetime.datetime.strptime(row[name], '%Y-%m-%d %H:%M')
            except (ValueError, TypeError, UnicodeError):
                raise Invalid(u'Ligne %d : date de %s invalide (AAAA-MM-JJ HH:MM).' % (line, label))
            check(stamp.strftime('%Y-%m-%d %H:%M') == row[name],
                  u'Ligne %d : format de %s attendu AAAA-MM-JJ HH:MM.' % (line, label))
            check(previous is None or stamp >= previous,
                  u'Ligne %d : %s antérieur à l’étape précédente.' % (line, label))
            previous = stamp
        if row.get('SamplePoint'):
            point = reference(row['SamplePoint'], 'SamplePoint')
            admitted = point.getRawSampleTypes()
            check(not admitted or api.get_uid(reference(row['SampleType'], 'SampleType')) in admitted,
                  u'Ligne %d : point incompatible avec le type d’échantillon.' % line)
        for name in sorted(REFS):
            if name not in row:
                continue
            values = row[name].split(';') if name in MULTI_REFS else [row[name]]
            objects = [reference(v.strip(), name) for v in values]
            uids = [api.get_uid(o) for o in objects]
            check(len(set(uids)) == len(uids),
                  u'Ligne %d : sélection répétée dans %s.' % (line, dict(SAMPLE + OPTIONAL_SAMPLE)[name]))
            if name == 'Contact':
                check(api.get_uid(api.get_parent(objects[0])) == api.get_uid(client),
                      u'Ligne %d, Contact (B) : choisissez un contact du client indiqué en A.' % line)
            if name == 'Analyses':
                for service in objects:
                    check(not getattr(service, 'getServiceConditions', lambda: [])(),
                          u'Conditions complémentaires : utiliser la réception manuelle.')
            row[name] = uids if name in MULTI_REFS else uids[0]
        planned.append(row)
    view = Submit(context, request)
    result = view.ajax_submit()
    if result.get('errors'):
        errors = result['errors']
        fields = errors.get('fielderrors', {}) if isinstance(errors, dict) else {}
        for name in sorted(fields):
            field, _, pos = name.rpartition('-')
            if pos.isdigit() and int(pos) < len(records):
                raise Invalid(u'Ligne %d : %s invalide.' % (records[int(pos)][0], field))
        raise Invalid(u'Réception refusée. Vérifier les champs et analyses demandées.')
    check(result.get('created') == len(records), u'Confirmation manuelle requise.')


def setup_items(context, typename):
    # objectValues(spec) filters by Zope meta_type, shared by Dexterity items.
    return (obj for obj in context.objectValues() if api.get_portal_type(obj) == typename)


def setup_values(context, typename, row, current=None):
    if typename == 'SampleType' and 'prefix' in row:
        check(not any(to_text(obj.getPrefix()).strip().lower() == row['prefix'].lower()
                      for obj in setup_items(context, typename) if current is None or api.get_uid(obj) != api.get_uid(current)), u'Préfixe déjà utilisé.')
    for name in ('hazardous', 'composite'):
        if name in row:
            check(row[name] in YES_NO, u'Choisir Oui ou Non.')
            row[name] = YES_NO[row[name]]
    for name in ('retention_period', 'sampling_frequency'):
        if name in row:
            check(re.match(r'^[0-9]{1,9}\Z', row[name]), u'Durée en minutes entières attendue.')
            row[name] = datetime.timedelta(minutes=int(row[name]))
    for name in SETUP_LINKS:
        if name in row:
            values = row[name].split(';') if name == 'sample_types' else [row[name]]
            links = [str(api.get_uid(reference(v.strip(), name, SETUP_LINKS))) for v in values]
            check(len(set(links)) == len(links), u'Référence en double.')
            row[name] = links


def apply(context, request, key, records):
    if key != 'repetitions' and any('_original' in row for _, row in records):
        from .excel_rows import apply_updates
        return apply_updates(context, key, schema(context, key)[0], records)
    if key == 'repetitions':
        from .repetitions import RepetitionsView, revision
        view = RepetitionsView(context, request)
        view.values = records
        request.form['revision'] = revision(context)
        previous = context.getInterimFields()
        view.save()
        log_change(key, api.get_uid(context), 'Modification', previous, context.getInterimFields())
        return
    if key == 'samples':
        return create_samples(context, request, records)
    if key in ('audit', 'corrective'):
        annotations = IAnnotations(context)
        module = audits if key == 'audit' else actions
        store = annotations.get(module.STORE) or audits.fresh()
        actor = to_text(getSecurityManager().getUser().getId())
        now = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        for line, row in records:
            values = {name: row.get(name, u'') for name, label in SCHEMAS[key][0]}
            try:
                if key == 'audit':
                    saved = audits.persist(store, 'create', '', store['revision'], values, actor, now)
                else:
                    saved = actions.persist(store, annotations.get(audits.STORE), 'create',
                                    parent_id(context), '', store['revision'], values, actor, now)
                log_change(key, saved['id'], u'Création', {}, row)
            except inv.Refused as error:
                raise Invalid(u'Ligne %d : %s' % (line, to_text(error.args[0])))
        annotations[module.STORE] = store
        return
    if key in STOCK:
        store = IAnnotations(context).get(STORE) or fresh()
        actor = to_text(getSecurityManager().getUser().getId())
        now = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    for line, row in records:
        try:
            if key in STOCK:
                action = 'location' if key == 'places' else 'create'
                if action == 'location':
                    check(inv.key(row['place']) not in store['places'], u'Emplacement existant.')
                else:
                    row['kind'] = key
                    row['level'] = {v: k for k, v in inv.LEVELS.items()}.get(row['level'])
                saved = post_entry(store, action, row, actor, True, now)
                log_change(key, saved['identifier'], u'Création', {}, saved['after'])
                continue
            if key == 'reference':
                typename = REFERENCES[api.get_portal_type(context)]
                row = {name: to_text(value) for name, value in row.items()}
                check(not any(to_text(o.Title()).strip().lower() == row['title'].lower()
                              for o in setup_items(context, typename)), u'Nom déjà utilisé.')
                setup_values(context, typename, row)
                if 'sort_key' in row:
                    check(re.match(r'^-?[0-9]{1,8}([.,][0-9]{1,5})?$', row['sort_key']))
                    row['sort_key'] = float(row['sort_key'].replace(',', '.'))
                schema_type = api.get_tool('portal_types').getTypeInfo(typename).lookupSchema()
                for name, value in row.items():
                    schema_type[name].bind(context).validate(value)
                obj = api.create(context, typename, **row)
                log_change(key, api.get_uid(obj), u'Création', {}, row)
                check(to_text(obj.Title()) == row['title'])
                for name in row:
                    if name in SETUP_LINKS:
                        stored = schema_type[name].get_raw(obj)
                        if isinstance(stored, string_types):
                            stored = [stored]
                        check(set(stored or []) == set(row[name]), u'Lien non enregistré.')
                    elif name in ('prefix', 'min_volume', 'hazardous', 'composite',
                                  'retention_period', 'sampling_frequency'):
                        check(schema_type[name].get(obj) == row[name], u'Valeur non enregistrée.')
                continue
            target = context
            if 'Client' in row:
                target = reference(row.pop('Client'), 'Client')
                if 'batches' not in available(target):
                    raise Unauthorized('Batch creation denied')
            if 'BatchLabels' in row:
                labels = [api.get_uid(reference(v.strip(), 'BatchLabels'))
                          for v in row['BatchLabels'].split(';')]
                check(len(set(labels)) == len(labels), u'Libellé dupliqué.')
                row['BatchLabels'] = labels
            if 'BatchDate' in row:
                date = datetime.datetime.strptime(row['BatchDate'], '%Y-%m-%d')
                row['BatchDate'] = DateTime(date.strftime('%Y/%m/%d'))
            typename = KINDS[key][0]
            if key == 'list_clientsfolder':
                check(not any(to_text(c.getClientID()).lower() == row['ClientID'].lower()
                              for c in target.objectValues('Client')), u'Identifiant client existant.')
            # Organisation.setTitle writes Name too. Avoid a generated title
            # replacing the submitted name during Archetypes initialization.
            values = dict(row)
            if key == 'list_clientsfolder':
                values['title'] = row['Name']
            obj = api.create(target, typename, **values)
            for name, value in row.items():
                field = obj.getField(name)
                check(field and field.checkPermission('edit', obj)
                      and not field.validate(value, obj), u'Champ invalide : ' + name)
            if key == 'list_clientsfolder':
                if to_text(obj.Title()) != to_text(row['Name']):
                    obj.getField('Name').set(obj, row['Name'])
                check(to_text(obj.Title()) == to_text(row['Name']) and
                      to_text(obj.getClientID()) == to_text(row['ClientID']),
                      u'Nom ou identifiant du client non enregistré.')
            obj.reindexObject()
            log_change(key, api.get_uid(obj), u'Création', {}, row)
        except (Invalid, inv.Refused) as exc:
            raise Invalid(u'Ligne %d : %s' % (line, to_text(exc.args[0])))
        except (TypeError, ValueError, UnicodeError):
            raise Invalid(u'Ligne %d : format invalide.' % line)
    if key in STOCK:
        IAnnotations(context)[STORE] = store


def sample_scope(context, sample):
    from .sample_excel import allowed
    if not allowed(sample):
        return False
    kind = api.get_portal_type(context)
    if kind == 'Client':
        return api.get_uid(sample.getClient()) == api.get_uid(context)
    if kind == 'Batch':
        return sample.getBatch() and api.get_uid(sample.getBatch()) == api.get_uid(context)
    return True


def existing_samples(context, client_uid):
    client = reference(to_text(client_uid), 'Client')
    kind = api.get_portal_type(context)
    owner = context if kind == 'Client' else context.getClient() if kind == 'Batch' else None
    check(not owner or api.get_uid(owner) == api.get_uid(client), u'Client hors contexte.')
    return [sample for sample in client.objectValues('AnalysisRequest')
            if sample_scope(context, sample)]


def update_samples(context, request, data, incoming):
    from .sample_excel import import_samples
    check(len(incoming) >= 3 and all(len(r) >= 2 for r in incoming))
    uid = incoming[2][1]
    check(re.match(r'^[a-fA-F0-9]{32}\Z', uid))
    first = api.get_object_by_uid(str(uid), None)
    check(first is not None and api.get_portal_type(first) == 'AnalysisRequest')
    client = first.getClient()
    for row in incoming[2:]:
        check(re.match(r'^[a-fA-F0-9]{32}\Z', row[1]))
        sample = api.get_object_by_uid(str(row[1]), None)
        check(sample is not None and api.get_portal_type(sample) == 'AnalysisRequest'
              and sample_scope(context, sample) and sample.getId() == row[0]
              and api.get_uid(sample.getClient()) == api.get_uid(client),
              u'Échantillon inaccessible ou hors contexte.')
    return import_samples(first, request, data, [row[1] for row in incoming[2:]])


def apply_once(context, request, key, nonce, records):
    """Commit data and replay marker in the same caller-owned transaction."""
    annotations = IAnnotations(context)
    history = annotations.get(HISTORY, {})
    check(nonce not in history, u'Ce gabarit a déjà été importé. Réexporter.')
    apply(context, request, key, records)
    updated = dict(history)
    updated[nonce] = (key, len(records), to_text(getSecurityManager().getUser().getId()),
                      datetime.datetime.utcnow().isoformat())
    annotations[HISTORY] = updated


class CreateBook(BrowserView):
    def __call__(self):
        request, context = self.request, self.context
        if request.get('REQUEST_METHOD') != 'POST':
            raise Unauthorized('POST required')
        CheckAuthenticator(request)
        key = request.form.get('kind')
        if request.form.get('task') == 'report':
            from .sample_book import report_book
            roles = set(getSecurityManager().getUser().getRolesInContext(context))
            if not (STAFF | {'StockManager'}).intersection(roles) or roles.intersection(
                    {'Client', 'ClientGuest', 'RegulatoryInspector', 'Anonymous'}):
                raise Unauthorized('Internal listing required')
            response = request.response
            response.setHeader('Cache-Control', 'private, no-store')
            try:
                raw = request.form.get('grid', '')
                check(0 < len(raw) <= MAX_BYTES)
                data = report_book(json.loads(raw))
            except (Invalid, TypeError, ValueError, RuntimeError):
                response.setStatus(400)
                return 'Tableau invalide ou trop volumineux.'
            response.setHeader('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response.setHeader('Content-Disposition', 'attachment; filename="Tableau.xlsx"')
            return data
        if key not in available(context):
            raise Unauthorized('Creation denied')
        response = request.response
        response.setHeader('Cache-Control', 'private, no-store')
        target = context.absolute_url()
        if key in STOCK:
            target += '/@@trimeta-inventory?tab=' + ('places' if key == 'places' else 'list')
        elif key == 'repetitions':
            target += '/@@trimeta-repetitions'
        elif key == 'audit':
            target += '/@@trimeta-audit'
        elif key == 'corrective':
            target += '/@@trimeta-corrective?audit_id=' + audits.audit.audit_id(request.form.get('audit_id', ''))
        elif key == 'samples' and context == api.get_portal():
            target += '/trimeta-dashboard'
        point = transaction.savepoint(optimistic=True)
        try:
            mode = request.form.get('task')
            if key == 'samples' and mode in ('clients', 'sample_ranges'):
                response.setHeader('Content-Type', 'application/json')
                if mode == 'clients':
                    return json.dumps([label[:-1].rsplit(u' [', 1) for label in
                                       options(context, key, 'Client')])
                return json.dumps(dict(count=len(existing_samples(context, request.form.get('sample_client'))),
                                       size=MAX_ROWS))
            if key == 'samples' and mode == 'export' and request.form.get('sample_mode') == 'existing':
                from .sample_excel import export_samples
                from .excel_rows import page_number
                offset = (page_number(request.form.get('sample_range', '1'))-1)*MAX_ROWS
                check(offset >= 0)
                items = existing_samples(context, request.form.get('sample_client'))[offset:offset+MAX_ROWS]
                check(items, u'Aucun échantillon modifiable dans cette sélection.')
                data = export_samples(items[0], request, [obj.getId() for obj in items])
                response.setHeader('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                response.setHeader('Content-Disposition', 'attachment; filename="Trimeta-samples-edit.xlsx"')
                return data
            columns, required = schema(context, key)
            if request.form.get('task') == 'ranges' and key not in ('samples', 'repetitions'):
                from .excel_rows import candidates
                count = sum(1 for item in candidates(context, key))
                response.setHeader('Content-Type', 'application/json')
                return json.dumps(dict(count=count, size=MAX_ROWS))
            if request.form.get('task') == 'export':
                data = template(context, key, columns, required)
                response.setHeader('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                response.setHeader('Content-Disposition', 'attachment; filename="Trimeta-%s.xlsx"' % key)
                return data
            upload = request.form.get('workbook')
            check(request.form.get('task') == 'import' and hasattr(upload, 'read'))
            data = upload.read(MAX_BYTES+1)
            incoming = None
            if key == 'samples':
                incoming = read_book(data, choices=True)
                if incoming[0][0].startswith('T1-'):
                    count = update_samples(context, request, data, incoming)
                    IStatusMessage(request).addStatusMessage(u'%d fiche(s) modifiée(s).' % count, type='info')
                    return response.redirect(target, status=303)
            nonce, records = parse(context, key, columns, required, data, incoming)
            apply_once(context, request, key, nonce, records)
            IStatusMessage(request).addStatusMessage(u'%d ligne(s) enregistrée(s).' % len(records), type='info')
        except Exception as exc:
            try:
                point.rollback()
            except Exception:
                transaction.doom()
                raise
            if not isinstance(exc, Invalid):
                raise
            if key == 'samples' and mode == 'export' and request.form.get('download') == 'inline':
                response.setStatus(422)
                response.setHeader('Content-Type', 'application/json')
                return json.dumps(dict(error=to_text(exc.args[0])))
            IStatusMessage(request).addStatusMessage(u'Aucune écriture. ' + to_text(exc.args[0]), type='error')
        return response.redirect(target, status=303)
