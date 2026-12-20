# -*- coding: utf-8 -*-
"""Sample header round-trip for internal staff, no workflow action."""
import binascii
import datetime
import hashlib
import json
import re

import transaction
from AccessControl import Unauthorized, getSecurityManager
from DateTime import DateTime
from Products.Archetypes.event import ObjectEditedEvent
from Products.Five.browser import BrowserView
from Products.statusmessages.interfaces import IStatusMessage
from bika.lims import api
from bika.lims.interfaces import IAnalysisRequest
from plone.protect import CheckAuthenticator, createToken
from plone.protect.authenticator import AuthenticatorView
from senaite.core.catalog import SAMPLE_CATALOG
from senaite.core.interfaces import IDataManager
from zope import event
from zope.i18n import translate

from ..compat import to_text
from ..security.resolver import protect_read
from .sample_book import MAX_BYTES, MAX_ROWS, MAX_COLUMNS, Invalid, check
from .sample_book import read_book, write_book
from .sample_decimal import DECIMAL
from .sampleheader import TrimetaSampleHeaderViewlet
from ..qualitydata.chronology import validation_errors, VALIDATED_FIELDS
from zope.i18nmessageid import MessageFactory

STAFF = {'Manager', 'LabManager', 'LabClerk', 'Analyst', 'Verifier',
         'Sampler', 'Preserver', 'LabTechnician'}
LOCKED = {'FinalValidator', 'Invoice', 'Client', 'Template', 'SampleType',
          'DatePublished'}
TYPES = {'datetime_ng', 'boolean', 'fixedpoint', 'uidreference',
         'string', 'text', 'emails_field'}


def allowed(sample):
    manager = getSecurityManager()
    roles = set(manager.getUser().getRolesInContext(sample))
    return (bool(STAFF.intersection(roles))
            and not roles.intersection({'Client', 'ClientGuest', 'RegulatoryInspector'})
            and manager.checkPermission('View', sample)
            and manager.checkPermission('Modify portal content', sample)
            and api.get_workflow_status_of(sample) in
            ('sample_due', 'sample_received', 'to_be_sampled', 'sampled',
             'to_be_preserved', 'to_be_verified'))


def layout(sample, request):
    if not allowed(sample):
        raise Unauthorized('Sample access denied')
    protect_read(sample)
    header = TrimetaSampleHeaderViewlet(
        sample, request, BrowserView(sample, request), None)
    config = header.get_configuration()
    names = []
    for group in ('prominent', 'standard'):
        if config[group+'_columns'] > 0:
            names.extend(config[group+'_fields'])
    for _, _, section in config['quality_sections']:
        names.extend(section)
    fields = header.fields
    result = {}
    for name in names:
        field = fields.get(name)
        if field is None or not field.checkPermission('view', sample):
            continue
        mode = header.get_field_mode(field)
        if mode not in ('view', 'edit'):
            continue
        editable = (mode == 'edit' and header.is_edit_allowed()
                    and name not in LOCKED and field.type in TYPES
                    and not getattr(field.widget, 'disabled', False))
        label = translate(header.get_field_label(field, mode), context=request)
        hint = u''
        if editable:
            if field.type == 'boolean':
                hint = u'0 / 1'
            elif field.type == 'datetime_ng':
                hint = u'AAAA-MM-JJ' + (u' HH:MM' if field.widget.show_time else u'')
            elif field.type == 'uidreference':
                hint = u'UID' + (u' ; UID' if field.multiValued else u'')
            elif type(field.widget).__name__ in ('SelectionWidget', 'PrioritySelectionWidget'):
                hint = u' / '.join(to_text(k) for k in field.Vocabulary(sample).keys() if k)
        result[name] = (field, bool(editable), to_text(label) +
                        (u' (' + hint + u')' if hint else u''))
    return result, [n for n in names if n in result]


def date_format(field):
    return '%Y-%m-%d %H:%M:%S' if field.widget.show_time else '%Y-%m-%d'


def display(field, sample):
    if field.type == 'uidreference':
        raw = field.getRaw(sample)
        values = []
        for uid in ((raw or []) if field.multiValued else [raw]):
            if not uid:
                continue
            obj = api.get_object_by_uid(uid, None)
            if obj is not None and getSecurityManager().checkPermission('View', obj):
                title = to_text(api.get_title(obj)).replace(';', ',')
                values.append(u'%s [%s]' % (title, uid))
            else:
                values.append(to_text(uid))
        return u';'.join(values)
    value = field.get(sample)
    if value is None:
        return u''
    if field.type == 'boolean':
        return u'1' if value else u'0'
    if field.type == 'datetime_ng':
        return to_text(value.strftime(date_format(field)))
    if isinstance(value, (list, tuple)):
        return u', '.join(map(to_text, value))
    return to_text(value).replace(u'\r\n', u'\n')


def references(field, sample, text):
    check(text.count(';') < 30)
    refs = []
    for part in text.split(';'):
        token = part.strip()
        if token.endswith(']') and ' [' in token:
            title, token = token[:-1].rsplit(' [', 1)
            target = api.get_object_by_uid(str(token), None) if re.match(
                r'^[a-fA-F0-9]{32}\Z', token) else None
            check(target is not None and getSecurityManager().checkPermission('View', target)
                  and title == to_text(api.get_title(target)).replace(';', ','))
        refs.append(token)
    check(len(refs) <= 30 and len(set(refs)) == len(refs)
          and (field.multiValued or len(refs) == 1))
    client = sample.getClient()
    for uid in refs:
        check(re.match(r'^[a-fA-F0-9]{32}\Z', uid))
        obj = api.get_object_by_uid(str(uid), None)
        check(obj is not None and obj.portal_type in field.allowed_types
              and getSecurityManager().checkPermission('View', obj)
              and api.is_active(obj))
        protect_read(obj)
        path = obj.getPhysicalPath()
        base = client.getPhysicalPath()
        belongs = path[:len(base)] == base
        if obj.portal_type in ('Contact', 'Batch'):
            check(belongs)
        if path[:len(base)-1] == base[:-1]:
            check(belongs)
        owner = obj.getField('Client') if hasattr(obj, 'getField') else None
        if owner:
            check(owner.getRaw(obj) in ('', None, client.UID()))
    return list(map(str, refs)) if field.multiValued else str(refs[0])


def parse(field, sample, text):
    name = field.getName()
    check(text == text.strip() and not text.startswith(('=', '@')))
    kind = field.type
    if kind == 'uidreference':
        value = references(field, sample, text)
    elif kind == 'boolean':
        check(text in ('0', '1'))
        value = text == '1'
    elif kind == 'datetime_ng':
        fmt = date_format(field)
        if field.widget.show_time and len(text) == 16:
            text += ':00'
        dt = datetime.datetime.strptime(str(text), fmt)
        check(dt.strftime(fmt) == text)
        value = DateTime(dt)
    elif kind == 'fixedpoint':
        value = text.replace(',', '.')
        check(DECIMAL.match(text) and len(value) <= 18 and
              len(value.partition('.')[2]) <= field.precision)
    else:
        if type(field.widget).__name__ in ('SelectionWidget', 'PrioritySelectionWidget'):
            check(text in [to_text(key) for key in field.Vocabulary(sample).keys()])
        value, errors = field.widget.process_form(sample, field, {name: text})
        check(not errors and value not in (None, '', []))
    check(not field.validate(value, sample))
    return value


def snapshot(context, request, ids):
    check(0 < len(ids) <= MAX_ROWS and len(set(ids)) == len(ids)
          and ids[0] == context.getId(), u'Vérifier les identifiants (50 maximum).')
    client = context.getClient()
    samples, layouts, names, labels, versions = [], [], [], {}, []
    for key in ids:
        check(re.match(r'^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}\Z', key))
        obj = client.get(str(key))
        if (not IAnalysisRequest.providedBy(obj) or obj.getId() != key or
                obj.getClient().UID() != client.UID() or not allowed(obj)):
            raise Unauthorized('Sample access denied')
        fields, order = layout(obj, request)
        samples.append(obj)
        layouts.append(fields)
        versions.append((binascii.hexlify(obj._p_serial).decode('ascii'),
                         api.get_workflow_status_of(obj)))
        for name in order:
            if name not in labels:
                names.append(name)
                labels[name] = fields[name][2]
    check(names and len(names) <= MAX_COLUMNS-2)
    rows = [[u'', u'UID'] + names, [u'Échantillon', u'Identifiant'] +
            [labels[n] for n in names]]
    editable = []
    for obj, fields in zip(samples, layouts):
        rows.append([to_text(obj.getId()), to_text(obj.UID())] + [
            display(fields[n][0], obj) if n in fields else u'' for n in names])
        editable.append([i for i, n in enumerate(names, 3)
                         if n in fields and fields[n][1]])
    raw = json.dumps([rows, editable, versions], ensure_ascii=True)
    extra = 'trimeta-header-v1-' + hashlib.sha256(raw.encode('ascii')).hexdigest()
    return samples, layouts, rows, editable, extra


def reference_options(typename, context):
    from senaite.core.catalog import CATALOG_MAPPINGS
    catalogs = dict(CATALOG_MAPPINGS).get(typename)
    if not catalogs:
        return []
    result = []
    manager = getSecurityManager()
    client = context if api.get_portal_type(context) == 'Client' else None
    if IAnalysisRequest.providedBy(context):
        client = context.getClient()
    for brain in api.search({'portal_type': typename}, catalog=catalogs[0]):
        obj = api.get_object(brain)
        if obj is None or not manager.checkPermission('View', obj) or not api.is_active(obj):
            continue
        if client is not None and typename in ('Client', 'Contact', 'Batch'):
            parent = obj if typename == 'Client' else api.get_parent(obj)
            if api.get_uid(parent) != api.get_uid(client):
                continue
        title = to_text(api.get_title(obj)).replace(';', ',')
        result.append(u'%s [%s]' % (title, api.get_uid(obj)))
    return sorted(result, key=lambda item: item.lower())


def sample_choices(field, sample, cache=None):
    from ..suggestions import SUGGESTION_FIELDS, list_suggestions
    from senaite.core.permissions import AddAnalysisRequest
    if field is None:
        return [], False
    name = field.getName()
    if field.type == 'boolean':
        return [u'0', u'1'], False
    if field.type == 'uidreference':
        values = []
        for typename in field.allowed_types:
            if cache is None or typename not in cache:
                options = reference_options(typename, sample)
                if cache is not None:
                    cache[typename] = options
            else:
                options = cache[typename]
            values.extend(options)
        return values, field.multiValued
    if type(field.widget).__name__ in ('SelectionWidget', 'PrioritySelectionWidget',
                                       'SelectOtherWidget', 'BikaSelectionWidget'):
        return ([to_text(k) for k in field.Vocabulary(sample).keys() if k is not None
                 and to_text(k).strip() and not (name == 'CodeArticle' and k == 'AUTRES')],
                type(field.widget).__name__ == 'SelectOtherWidget')
    if name in SUGGESTION_FIELDS and getSecurityManager().checkPermission(AddAnalysisRequest, sample):
        return list_suggestions(name), True
    return [], False


def export_samples(context, request, ids):
    samples, layouts, rows, editable, extra = snapshot(context, request, ids)
    required = [[col for col in mask if fields[rows[0][col-1]][0].required]
                for fields, mask in zip(layouts, editable)]
    rows[0][0] = u'T1-' + createToken(extra=extra)
    choices, extensible, cache = {}, set(), {}
    for i, (obj, fields, mask) in enumerate(zip(samples, layouts, editable), 3):
        for j in mask:
            values, other = sample_choices(fields[rows[0][j-1]][0], obj, cache)
            if values:
                choices[i, j] = values
                if other:
                    extensible.add((i, j))
    return write_book(rows, editable, required=required, choices=choices, extensible=extensible)


def import_samples(context, request, data, selected=None):
    incoming = read_book(data, choices=True)
    if selected is not None:
        check([row[1] for row in incoming[2:]] == selected,
              u'La sélection ne correspond pas au classeur.')
    samples, layouts, rows, editable, extra = snapshot(
        context, request, [r[0] for r in incoming[2:]])
    token = incoming[0][0]
    check(re.match(r'^T1-[a-zA-Z0-9_-]{16,128}\Z', token))
    proof = AuthenticatorView(context, {'_authenticator': str(token[3:])})
    check(proof.verify(extra=extra),
          u'Modèle périmé, modifié ou autre utilisateur. Réexporter.')
    rows[0][0] = token
    check(incoming[:2] == rows[:2], u'En-têtes modifiés.')
    plans = []
    codes = set()
    for k, sample in enumerate(samples):
        changes = {}
        for i, (old, new) in enumerate(zip(rows[k+2], incoming[k+2]), 1):
            if old == new:
                continue
            name = rows[0][i-1] if i > 1 else 'ID'
            where = u'Ligne %d, %s' % (k+3, name)
            check(i in editable[k], where + u' en lecture seule.')
            if not new:
                check(not layouts[k][name][0].required, where + u' obligatoire.')
                continue
            try:
                changes[name] = parse(layouts[k][name][0], sample, new)
            except (ValueError, TypeError, Invalid, UnicodeError):
                raise Invalid(where + u' incorrect.')
        if any(name in changes for name in VALIDATED_FIELDS):
            invalid = validation_errors(sample, changes, names=changes)
            for name, message in sorted(invalid.items()):
                raise Invalid(u'Ligne %d, %s : %s' % (k+3, name, translate(
                    MessageFactory("senaite.trimeta.samplefields")(message), context=request)))
        if 'SampleCode' in changes:
            code = changes['SampleCode']
            catalog = api.get_tool(SAMPLE_CATALOG)
            check('getSampleCode' in catalog.indexes(),
                  u'Index des codes absent. Import annulé.')
            check(code not in codes and not catalog.unrestrictedSearchResults(
                getSampleCode=code), u'Ligne %d, code indisponible.' % (k+3))
            codes.add(code)
        if changes:
            plans.append((sample, changes))
    point = transaction.savepoint(optimistic=True)
    try:
        for sample, changes in plans:
            fields, _ = layout(sample, request)
            from .excel_log import record
            before = {n: display(fields[n][0], sample) for n in changes}
            dm = IDataManager(sample)
            for name in rows[0][2:]:
                if name in changes:
                    check(fields[name][1])
                    dm.set(name, changes[name])
            sample.reindexObject()
            event.notify(ObjectEditedEvent(sample))
            record('samples', api.get_uid(sample), u'Modification', before,
                   {n: display(fields[n][0], sample) for n in changes})
    except Exception:
        point.rollback()
        raise
    return len(plans)


class SampleExcel(BrowserView):
    selected = None

    def selection(self):
        if not allowed(self.context):
            raise Unauthorized('Sample access denied')
        return self.context, [self.context.getId()] + to_text(
            self.request.form.get('samples')).split()

    def __call__(self):
        request = self.request
        if request.get('REQUEST_METHOD') != 'POST':
            raise Unauthorized('POST and internal sample permission required')
        CheckAuthenticator(request)
        response = request.response
        response.setHeader('Cache-Control', 'private, no-store')
        form = request.form
        target = self.context
        try:
            target, ids = self.selection()
            if form.get('task') == 'export':
                data = export_samples(target, request, ids)
                response.setHeader('Content-Type',
                                   'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                response.setHeader('Content-Disposition', 'attachment; filename="Trimeta.xlsx"')
                return data
            upload = form.get('workbook')
            check(form.get('task') == 'import' and hasattr(upload, 'read'))
            count = import_samples(target, request, upload.read(MAX_BYTES+1), self.selected)
            IStatusMessage(request).addStatusMessage(
                u'%d fiche(s) mise(s) à jour.' % count, type='info')
        except Invalid as error:
            IStatusMessage(request).addStatusMessage(error.args[0], type='error')
        return response.redirect(target.absolute_url(), status=303)


class SelectedSamplesExcel(SampleExcel):
    """Current page selection only. Sorting makes a UI re-sort harmless."""

    def selection(self):
        raw = to_text(self.request.form.get('selection'))
        check(len(raw) <= 33 * MAX_ROWS)
        uids = sorted(raw.split())
        check(0 < len(uids) <= MAX_ROWS and len(set(uids)) == len(uids),
              u'Sélectionner 1 à 50 échantillons différents.')
        items = []
        for uid in uids:
            check(re.match(r'^[a-fA-F0-9]{32}\Z', uid))
            obj = api.get_object_by_uid(str(uid), None)
            if (not IAnalysisRequest.providedBy(obj) or not allowed(obj)
                    or obj.UID() != uid):
                raise Unauthorized('Selection unavailable')
            if items:
                check(obj.getClient().UID() == items[0].getClient().UID(),
                      u'Sélectionner un seul client.')
            items.append(obj)
        self.selected = uids
        return items[0], [obj.getId() for obj in items]
