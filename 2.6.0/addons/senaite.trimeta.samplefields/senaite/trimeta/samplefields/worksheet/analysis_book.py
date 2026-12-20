# -*- coding: utf-8 -*-
"""Bounded, authenticated workbook for editable routine analysis columns."""
import hashlib
import json
import re
from decimal import Decimal

from AccessControl import getSecurityManager
from bika.lims import api
from plone.protect import createToken
from plone.protect.authenticator import AuthenticatorView
from senaite.core.permissions import ViewResults

from .. import analysts
from ..browser.analyst import assign_contact
from ..browser.sample_book import MAX_BYTES, MAX_COLUMNS, MAX_ROWS, Invalid
from ..browser.sample_book import check, read_book, write_book
from ..compat import to_text
from ..security.ajax import apply_ajax_save_queue, fixed_interim_keys
from ..security.ledger import get_metadata_locks
from ..security.metadata import has_scientific_result, is_calculation_participant
from ..security.resolver import protect_read
from ..security.revision import capture_revision
from ..security.snapshot import object_uid
from ..security.submit import TrimetaSubmitAdapter
from .csv_exchange import internal
from .csv_preview import DECIMAL, PreviewError

BASE = ('UID', 'Echantillon', 'Analyse', 'Result', 'Unit', 'Method',
        'Instrument', 'Uncertainty', 'Remarks', 'Hidden', 'ContactUID')
REFS = ('Method', 'Instrument', 'ContactUID')


def current(item):
    result = dict(UID=object_uid(item), Echantillon=api.get_id(item.getRequest()),
                  Analyse=item.getKeyword(), Result=item.getResult(),
                  Method=item.getRawMethod(), Instrument=item.getRawInstrument(),
                  Unit=item.getUnit(), Uncertainty=item.getUncertainty(),
                  Remarks=item.getRemarks(), Hidden='1' if item.getHidden() else '0')
    for entry in item.getInterimFields():
        if not entry.get('hidden'):
            result['Mesure.' + entry['keyword']] = entry.get('value')
    field = item.getField(analysts.FIELD)
    if field:
        result['ContactUID'] = field.getRaw(item)
    return {k: to_text(v).replace(u'\r\n', u'\n') for k, v in result.items()}


def writable(item, listing, record):
    names = set()
    field = item.getField(analysts.FIELD)
    if field and analysts.can_assign(item) and field.checkPermission('set', item):
        names.add('ContactUID')
    actor = getSecurityManager().getUser().getId()
    if (item.getAnalyst() not in ('', None, actor)
            or not listing.is_analysis_edition_allowed(item)):
        return names
    TrimetaSubmitAdapter(listing.context, listing.request)._check_analysis(item)
    calc = item.getCalculation()
    if calc is not None and not item.getDependencies():
        try:
            keys = fixed_interim_keys(item)
        except ValueError:
            return names
        if (item.getField('InterimFields').checkPermission('set', item)
                and item.getField('Result').checkPermission('set', item)):
            names.update('Mesure.' + f['keyword'] for f in item.getInterimFields()
                         if not f.get('hidden') and f['keyword'] in keys)
        return names
    if calc is not None:
        return names
    possible = ['Remarks']
    if 'Hidden' in listing.columns:
        possible.append('Hidden')
    if listing.is_uncertainty_edition_allowed(item):
        possible.append('Uncertainty')
    if (listing.is_result_edition_allowed(item) and
            ((item.getResultType() in ('numeric', 'string') and not item.getResultOptions())
             or (item.getResultType() == 'select' and item.getResultOptions()))
            and not item.getDetectionLimitOperand()):
        possible.append('Result')
    if (not is_calculation_participant(item) and not has_scientific_result(item)
            and record.get('metadata_lock_version') == 1
            and object_uid(item) not in get_metadata_locks(record)):
        possible.extend(('Method', 'Instrument'))
        if listing.get_unit_vocabulary(item):
            possible.append('Unit')
    for name in possible:
        field = item.getField(name)
        if field and field.checkPermission('set', item):
            names.add(name)
    return names


def project(view, listing):
    manager = getSecurityManager()
    records, items = {}, {}
    columns = set()
    protect_read(view.context)
    for item in view.analyses():
        if (item.portal_type != 'Analysis' or
                api.get_workflow_status_of(item) not in view.states or
                not manager.checkPermission('View', item) or
                not manager.checkPermission(ViewResults, item)):
            continue
        sample = item.getRequest()
        if not internal(item) or not internal(sample):
            continue
        if not manager.checkPermission('View', sample) or not api.is_active(sample):
            continue
        if view.point:
            check(object_uid(sample) == object_uid(view.context))
        else:
            check(item.getWorksheet() and object_uid(item.getWorksheet()) == object_uid(view.context))
        protect_read(item)
        uid = object_uid(item)
        sid = object_uid(sample)
        if sid not in records:
            records[sid] = capture_revision(sample)[-1]
        editable = writable(item, listing, records[sid])
        if not editable:
            continue
        values = current(item)
        for name in list(values):
            if name in BASE[:3]:
                continue
            attr = 'InterimFields' if name.startswith('Mesure.') else name
            field = item.getField(analysts.FIELD if attr == 'ContactUID' else attr)
            if not field or not field.checkPermission('view', item):
                editable.discard(name)
                del values[name]
        if editable:
            check(uid not in items)
            items[uid] = item, values, editable
            columns.update(values)
            check(len(items) <= MAX_ROWS, u'Plus de 50 analyses. Utiliser les fiches.')
    check(items, u'Aucune colonne modifiable.')
    headers = list(BASE) + sorted(columns.difference(BASE))
    check(len(headers) <= MAX_COLUMNS)
    rows = [[u'', u'SENAITE', u'Trimeta'] + [to_text(n) for n in headers[3:]], headers]
    masks, states = [], []
    for uid in sorted(items):
        item, values, editable = items[uid]
        rows.append([values.get(n, u'') for n in headers])
        masks.append([i for i, n in enumerate(headers, 1) if n in editable])
        states.append([api.get_workflow_status_of(item), item.getAnalyst(),
                       item.getResultType(), item.getResultOptions(),
                       analysts.revision(item) if 'ContactUID' in editable else None])
    signed = [object_uid(view.context), view.point, rows, masks, states,
              {sid: r['snapshot'] for sid, r in records.items()}]
    raw = json.dumps(signed, sort_keys=True, ensure_ascii=True)
    extra = 'trimeta-analysis-v1-' + hashlib.sha256(raw.encode('ascii')).hexdigest()
    return rows, masks, items, extra


def choices_for(listing, item, name):
    if name == 'Hidden':
        return [u'0', u'1']
    if name == 'ContactUID':
        objects = analysts.eligible_analysts()
    else:
        if name == 'Unit':
            values = listing.get_unit_vocabulary(item)
        elif name == 'Method':
            values = listing.get_methods_vocabulary(item)
        elif name == 'Instrument':
            values = listing.get_instruments_vocabulary(item, method=item.getMethod())
        elif name == 'Result' and item.getResultType() == 'select':
            values = item.getResultOptions()
        else:
            return []
        ids = [to_text(v['ResultValue']) for v in values
               if not v.get('disabled') and v.get('ResultValue') not in ('', None)]
        if name not in REFS:
            return ids
        objects = [api.get_object_by_uid(str(uid), None) for uid in ids if api.is_uid(uid)]
    return [u'%s [%s]' % (to_text(api.get_title(obj)), api.get_uid(obj))
            for obj in objects if obj is not None and api.is_active(obj)
            and getSecurityManager().checkPermission('View', obj)]


def normalize(name, value, item):
    check(value == value.strip() and len(value) <= 2048)
    if name in REFS:
        check(re.match(r'^[a-fA-F0-9]{32}\Z', value))
        return str(value)
    if name == 'Result' and item.getResultType() == 'select':
        check(value in [to_text(opt.get('ResultValue')) for opt in item.getResultOptions()
                        if not opt.get('disabled')])
        return value
    if name in ('Unit', 'Remarks') or (
            name == 'Result' and item.getResultType() == 'string'):
        check(not value.startswith(('=', '@')) and '<' not in value and '>' not in value)
        return value
    if name == 'Hidden':
        check(value in ('1', '0'))
        return value == '1'
    check(len(value) <= 64 and DECIMAL.match(value))
    numeric = value.replace(',', '.')
    check(name != 'Uncertainty' or Decimal(numeric) >= 0)
    return str(numeric)


def exchange_book(view, listing, action):
    try:
        return exchange(view, listing, action)
    except Invalid as exc:
        raise PreviewError('invalid_book', getattr(exc, 'line', 0))


def exchange(view, listing, action):
    rows, masks, items, extra = project(view, listing)
    if action == 'export':
        rows[0][0] = u'T1-' + createToken(extra=extra)
        required, choices = [], {}
        for i, (row, mask) in enumerate(zip(rows[2:], masks), 3):
            obj = items[str(row[0])][0]
            for j in mask:
                options = choices_for(listing, obj, rows[1][j-1])
                if options:
                    choices[i, j] = options
            required.append([j for j in mask if rows[1][j-1] == "Result" or
                             getattr(obj.getField(rows[1][j-1]), "required", False)])
        return write_book(rows, masks, required=required, choices=choices)
    upload = view.request.form.get('worksheet_file')
    check(hasattr(upload, 'read'))
    actual = read_book(upload.read(MAX_BYTES+1), choices=True)
    token = actual[0][0]
    check(re.match(r'^T1-[a-f0-9]{40}\Z', token))
    check(AuthenticatorView(view.context, {'_authenticator': str(token[3:])}).verify(extra=extra))
    rows[0][0] = token
    check(len(actual) == len(rows) and actual[:2] == rows[:2])
    queue, contacts, expected = {}, {}, {}
    previous = {}
    for k, row in enumerate(rows[2:]):
        uid = str(row[0])
        for j, old in enumerate(row):
            new = actual[k+2][j]
            if old == new:
                continue
            name = rows[1][j]
            try:
                check(j+1 in masks[k])
                if not new:
                    continue
                if name in REFS and new.endswith(']'):
                    check(new in choices_for(listing, items[uid][0], name))
                    new = new.rsplit('[', 1)[-1][:-1]
                value = normalize(name, new, items[uid][0])
            except Invalid:
                raise PreviewError('invalid_cell', k+3)
            expected[uid, name] = value
            previous.setdefault(uid, {})[name] = old
            if name == 'ContactUID':
                contacts[uid] = value
            else:
                key = name.split('.', 1)[1] if name.startswith('Mesure.') else name
                queue.setdefault(uid, {})[key] = value
    if contacts:
        allowed = {api.get_uid(c): c for c in analysts.eligible_analysts()}
        check(set(contacts.values()).issubset(allowed))
        listing._check_capture_scope(contacts)
        for uid in sorted(contacts):
            protect_read(allowed[contacts[uid]])
            obj = items[uid][0]
            assign_contact(obj, contacts[uid], analysts.revision(obj))
    if queue:
        listing._check_capture_scope(queue)
        apply_ajax_save_queue(listing, queue)
    for (uid, name), value in expected.items():
        stored = current(items[uid][0])[name]
        if name == 'Hidden':
            check(stored == ('1' if value else '0'))
        elif name in REFS or name in ('Remarks', 'Unit') or (
                name == 'Result' and items[uid][0].getResultType() != 'numeric'):
            check(stored == value)
        else:
            check(Decimal(stored.replace(',', '.')) == Decimal(value))
    from ..browser.excel_log import record
    for uid, before in previous.items():
        saved = current(items[uid][0])
        record('analyses', uid, u'Modification', before, {n: saved[n] for n in before})
    return len(set(queue).union(contacts))
