# -*- coding: utf-8 -*-
"""Bounded, signed snapshots of existing records in creation workbooks."""
import datetime
from itertools import islice

from AccessControl import getSecurityManager
from bika.lims import api
from DateTime import DateTime
from Products.Archetypes.event import ObjectEditedEvent
from zope import event
from zope.annotation.interfaces import IAnnotations
from zope.lifecycleevent import ObjectModifiedEvent

from ..compat import to_text, string_types
from .. import inventory as inv
from .sample_book import MAX_ROWS, check, Invalid
from . import bulk_create as bulk
from .excel_log import record, admin

FIXED = {'places': {'place'}, 'equipment': {'code', 'unit', 'amount'},
         'supply': {'code', 'unit', 'amount'}, 'batches': {'Client'}}
IDENTITY = u'Référence protégée'
ARCHIVE = u'Motif d’archivage (admin uniquement)'


def page_number(value):
    value = to_text(value)
    check(value.isdigit() and len(value) <= 5, u'Numéro de page invalide.')
    return int(value)


def linked(raw):
    if not raw:
        return u''
    out = []
    for uid in ([raw] if isinstance(raw, string_types) else raw):
        obj = api.get_object_by_uid(str(uid), None)
        check(obj is not None and getSecurityManager().checkPermission('View', obj),
              u'Référence inaccessible.')
        out.append(u'%s [%s]' % (to_text(api.get_title(obj)).replace(';', ','), uid))
    return u'; '.join(out)


def native(obj, key, names):
    manager = getSecurityManager()
    editable = manager.checkPermission('Modify portal content', obj)
    locked = set(FIXED.get(key, ()))
    values = {}
    dx = key == 'reference'
    if dx:
        schema = api.get_tool('portal_types').getTypeInfo(api.get_portal_type(obj)).lookupSchema()
    for name in names:
        if not editable:
            locked.add(name)
        if dx:
            field = schema[name]
            if field.readonly:
                locked.add(name)
            val = linked(field.get_raw(obj)) if name in bulk.SETUP_LINKS else field.get(obj)
        else:
            field = obj.getField(name)
            if field is None or not field.checkPermission('view', obj):
                locked.add(name)
                values[name] = u''
                continue
            if not field.checkPermission('edit', obj):
                locked.add(name)
            if name in ('Client', 'BatchLabels'):
                val = linked(field.getRaw(obj))
            else:
                val = field.get(obj)
        if isinstance(val, datetime.timedelta):
            if val.seconds % 60 or val.microseconds:
                locked.add(name)
            val = int(val.total_seconds() // 60)
        elif isinstance(val, bool):
            val = u'Oui' if val else u'Non'
        elif name == 'BatchDate' and val:
            val = val.strftime('%Y-%m-%d')
        values[name] = to_text(val)
    return values, locked


def candidates(context, key):
    if key in bulk.STOCK:
        store = IAnnotations(context).get(bulk.STORE) or bulk.fresh()
        if key == 'places':
            for name, item in sorted(store['places'].items()):
                yield name, item
        else:
            for code, item in store['items'].items():
                if item['kind'] == key and not item.get('archived'):
                    yield code, item
    elif key in ('audit', 'corrective'):
        module = bulk.audits if key == 'audit' else bulk.actions
        store = IAnnotations(context).get(module.STORE) or bulk.audits.fresh()
        parent = bulk.parent_id(context) if key == 'corrective' else None
        for code, item in store['items'].items():
            if not item.get('archived') and (parent is None or parent == item['audit_id']):
                yield code, item
    else:
        typename = (bulk.REFERENCES[api.get_portal_type(context)] if key == 'reference'
                    else bulk.KINDS[key][0])
        manager = getSecurityManager()
        for oid in sorted(context.objectIds()):
            obj = context._getOb(oid)
            if (api.get_portal_type(obj) == typename and manager.checkPermission('View', obj)
                    and api.is_active(obj) and (key != 'batches' or
                    api.get_workflow_status_of(obj) == 'open')):
                yield api.get_uid(obj), obj


def snapshot(context, key, columns, page):
    if not page:
        return []
    names = [n for n, label in columns]
    start = (page-1)*MAX_ROWS
    result = []
    for uid, obj in islice(candidates(context, key), start, start+MAX_ROWS):
        if key in bulk.STOCK or key in ('audit', 'corrective'):
            locked = set(FIXED.get(key, ()))
            if obj.get('closure') or obj.get('verification'):
                locked.update(names)
            values = dict(obj)
            if key == 'places':
                values['place'] = obj['name']
            if key in ('supply', 'equipment'):
                values.update(level=inv.LEVELS[obj['level']], amount=inv.fmt(obj['initial']),
                              minimum=inv.fmt(obj['minimum']))
        else:
            values, locked = native(obj, key, names)
        result.append((to_text(uid), obj, [to_text(values.get(n)) for n in names], sorted(locked)))
    check(page == 1 or result, u'Page sans fiche. Choisir une page précédente.')
    return result


def signature(labels, page, source):
    return [labels, page, [(uid, values, locked) for uid, obj, values, locked in source]]


def modify(context, key, obj, before, changes):
    if key in bulk.STOCK or key in ('audit', 'corrective'):
        row = dict(before)
        row.update(changes)
        annotations = IAnnotations(context)
        actor = to_text(getSecurityManager().getUser().getId())
        now = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        if key in bulk.STOCK:
            store = annotations.get(bulk.STORE) or bulk.fresh()
            if key != 'places':
                row['level'] = {v: k for k, v in inv.LEVELS.items()}.get(row['level'])
                row.pop('amount')
            bulk.post_entry(store, 'location' if key == 'places' else 'update',
                            row, actor, True, now)
            annotations[bulk.STORE] = store
        elif key == 'audit':
            store = annotations[bulk.audits.STORE]
            bulk.audits.persist(store, 'update', obj['id'], store['revision'], row, actor, now)
        else:
            store = annotations[bulk.actions.STORE]
            bulk.actions.persist(store, annotations[bulk.audits.STORE], 'update',
                                 bulk.parent_id(context), obj['id'], store['revision'], row, actor, now)
        return
    check(getSecurityManager().checkPermission('Modify portal content', obj))
    if key == 'reference':
        typename = api.get_portal_type(obj)
        schema = api.get_tool('portal_types').getTypeInfo(typename).lookupSchema()
        values = dict(before)
        values.update(changes)
        if 'title' in changes:
            check(not any(api.get_uid(other) != api.get_uid(obj) and
                          to_text(other.Title()).strip().lower() == values['title'].lower()
                          for other in bulk.setup_items(context, typename)), u'Nom déjà utilisé.')
        nonempty = {n: v for n, v in changes.items() if v}
        bulk.setup_values(context, typename, nonempty, obj)
        for name in changes:
            field = schema[name].bind(obj)
            value = nonempty.get(name, field.missing_value)
            if name == 'sort_key' and value:
                value = float(value.replace(',', '.'))
                check(abs(value) < 100000000)
            field.validate(value)
            field.set(obj, value)
        event.notify(ObjectModifiedEvent(obj))
    else:
        for name, value in changes.items():
            field = obj.getField(name)
            check(field and field.checkPermission('edit', obj) and field.checkPermission('view', obj))
            if name == 'BatchDate':
                value = DateTime(datetime.datetime.strptime(value, '%Y-%m-%d')) if value else None
            if name == 'BatchLabels':
                value = [api.get_uid(bulk.reference(x.strip(), name)) for x in value.split(';') if x]
                check(len(set(value)) == len(value))
            if name == 'ClientID':
                check(not any(api.get_uid(c) != api.get_uid(obj) and
                              to_text(c.getClientID()).lower() == value.lower()
                              for c in context.objectValues('Client')), u'Identifiant client existant.')
            check(not field.validate(value, obj), u'Champ invalide : ' + name)
            field.getMutator(obj)(value)
        event.notify(ObjectEditedEvent(obj))
    obj.reindexObject()


def archive(context, key, uid, obj, before, reason):
    check(admin() and 1 <= len(reason.strip()) <= 512, u'Administrateur et motif obligatoires.')
    annotations = IAnnotations(context)
    now = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    actor = to_text(getSecurityManager().getUser().getId())
    marker = dict(actor=actor, reason=reason, date=now)
    if key in bulk.STOCK:
        store = annotations.get(bulk.STORE) or bulk.fresh()
        if key == 'places':
            bulk.post_entry(store, 'remove', dict(place=obj['name'], note=reason), actor, True, now)
        else:
            check(not obj['balance'] and not obj['issued'] and not obj.get('instrument_uid'),
                  u'Article en stock, en service ou lié à un instrument.')
            updated = dict(obj, archived=marker)
            store['items'][uid] = updated
            store['revision'] += 1
            n = store['revision']
            check(store['journal'].insert(n, dict(number=n, action=u'Archivage', identifier=uid,
                  actor=actor, date=now, before=obj, after=updated, raw='', amount='', note=reason)))
        annotations[bulk.STORE] = store
    elif key in ('audit', 'corrective'):
        module = bulk.audits if key == 'audit' else bulk.actions
        check(obj.get('closure') or obj.get('verification'), u'Clôture ou vérification préalable requise.')
        store = annotations[module.STORE]
        store['revision'] += 1
        store['items'][uid] = dict(obj, archived=marker)
    else:
        workflow = api.get_tool('portal_workflow')
        action = 'close' if key == 'batches' else 'deactivate'
        check(action in [t['id'] for t in workflow.getTransitionsFor(obj)],
              u'Archivage interdit par le workflow.')
        workflow.doActionFor(obj, action, comment=reason)
        obj.reindexObject()
        check(api.get_workflow_status_of(obj) == ('closed' if key == 'batches' else 'inactive'))
    record(key, uid, u'Archivage', before, marker, reason)


def apply_updates(context, key, columns, records):
    names = [name for name, label in columns]
    for line, row in records:
        if '_original' not in row:
            bulk.apply(context, context.REQUEST, key, [(line, row)])
            continue
        uid, obj, values, locked = row['_original']
        before = dict(zip(names, values))
        changes = row['_changes']
        try:
            if row.get('_archive'):
                archive(context, key, uid, obj, before, row['_archive'])
                continue
            modify(context, key, obj, before, changes)
            if key not in bulk.STOCK + ('audit', 'corrective'):
                saved, _ = native(obj, key, changes)
                check(saved == changes, u'Valeur non enregistrée. Vérifier la fiche.')
            record(key, uid, 'Modification', {n: before[n] for n in changes}, changes)
        except (Invalid, inv.Refused, ValueError, TypeError) as exc:
            msg = to_text(exc.args[0]) if isinstance(exc, (Invalid, inv.Refused)) else u'Valeur invalide.'
            raise Invalid(u'Ligne %d : %s' % (line, msg))
