# -*- coding: utf-8 -*-
"""Portal-local inventory. A single revision serializes competing stock writes."""
from __future__ import unicode_literals

import datetime
import hashlib
import json

import transaction
from AccessControl import Unauthorized, getSecurityManager
from BTrees.OOBTree import OOBTree
from persistent.mapping import PersistentMapping
from plone.protect import CheckAuthenticator, createToken
from plone.protect.authenticator import AuthenticatorView
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from Products.statusmessages.interfaces import IStatusMessage
from zope.annotation.interfaces import IAnnotations

from bika.lims import api
from senaite.core.catalog import SETUP_CATALOG
from .. import inventory as inv
from ..compat import to_text
from .excel_log import admin, record as log_change
from .sample_book import MAX_BYTES, Invalid, read_book, write_book

STORE = 'senaite.trimeta.inventory.v1'
OPERATIONS = ('use', 'issue', 'return')
COLUMNS = ['Code', 'Article', 'Lot', 'Emplacement', 'Unité', 'Disponible',
           'Mouvement', 'Quantité', 'Observation']


def access(site, allow_summary=False):
    user = getSecurityManager().getUser()
    return inv.stock_role(user.getRolesInContext(site), user.getId(), allow_summary)


def fresh():
    return PersistentMapping(dict(revision=0, items=OOBTree(), journal=OOBTree(),
                                  places=inv.locations(), lists=dict(inv.DEFAULTS)))


def readable_instrument(uid):
    uid = inv.instrument_uid(uid)
    obj = api.get_object_by_uid(uid, default=None)
    manager = getSecurityManager()
    inv.require(obj is not None and api.get_portal_type(obj) == 'Instrument'
                and api.get_uid(obj) == uid
                and manager.checkPermission('View', obj),
                'Équipement introuvable ou inaccessible.')
    return obj


def instrument_details(site, row):
    """Read the native instrument, without copying or exposing hidden references."""
    if not access(site) or row.get('kind') != 'equipment' or not row.get('instrument_uid'):
        return {}
    try:
        obj = readable_instrument(row['instrument_uid'])
    except inv.Refused:
        return {}
    manager = getSecurityManager()
    facts = []
    for name, label, target_type in (
            ('Manufacturer', 'Fabricant', 'Manufacturer'),
            ('Supplier', 'Fournisseur de l’instrument', 'Supplier'),
            ('Model', 'Modèle / référence', None),
            ('SerialNo', 'Numéro de série de l’instrument', None),
            ('AssetNumber', 'Identifiant du matériel', None),
            ('Methods', 'Méthodes compatibles', 'Method'),
            ('InstrumentLocation', 'Emplacement de l’instrument', 'InstrumentLocation')):
        field = obj.getField(name)
        if field is None or not field.checkPermission('view', obj):
            continue
        if target_type:
            value = field.get(obj)
            refs = value if isinstance(value, (list, tuple)) else [value]
            titles = [to_text(ref.Title()) for ref in refs if ref is not None
                      and api.get_portal_type(ref) == target_type
                      and manager.checkPermission('View', ref)]
            value = ', '.join(sorted(set(titles), key=lambda title: title.lower()))
        else:
            value = to_text(field.get(obj) or '')
        if value:
            facts.append(dict(label=label, value=value))
    url = obj.absolute_url()
    return dict(title=to_text(obj.Title()), url=url,
                life_url=url + '/@@trimeta-equipment-life',
                timeline_url=url + '/@@trimeta-equipment-timeline', facts=facts)


def post_entry(store, operation, form, actor, manager, now):
    if not manager and operation not in OPERATIONS:
        raise Unauthorized('Inventory manager required')
    inv.require(operation in inv.ACTIONS)
    inv.require(not set(form).intersection({
        'balance', 'initial', 'adjusted', 'used', 'received', 'issued', 'retired',
        'actor', 'revision', 'journal'}), 'Champ protégé.')
    if 'instrument_uid' in form and (not manager or operation != 'update'):
        raise Unauthorized('Equipment linkage requires inventory manager')
    lists, places = dict(store['lists']), dict(store['places'])
    items = store['items']
    note = inv.clean(form.get('note', ''), limit=512)
    raw = ''
    amount = None
    if operation in ('location', 'remove'):
        token, old, new = inv.place_change(operation, form, places, items, lists, note)
        identifier = (new or old)['name']
        if new:
            places[token] = new
        else:
            del places[token]
    else:
        identifier = inv.code(form.get('code', ''))
        old = items.get(identifier)
        inv.require(not old or not old.get('archived'), 'Article archivé.')
        new, amount = inv.change(operation, old, form, lists, places, now[:10])
        if 'instrument_uid' in form:
            uid = form['instrument_uid']
            inv.require(not old.get('instrument_uid') or uid == old['instrument_uid'],
                        'Le rattachement existant est conservé.')
            if uid:
                readable_instrument(uid)
                new = inv.link_instrument(new, items, uid)
        if amount is not None:
            raw = inv.clean(form['amount'])
        new['note'] = note if operation in ('create', 'update') else old['note']
        items[identifier] = new
        for name in set([new['place'], (old or new)['place']]):
            token = inv.key(name)
            place = places[token]
            if place['occupancy'] == 'Indisponible':
                continue
            if name == new['place'] and new['balance'] > 0:
                if place['occupancy'] == 'Vide':
                    places[token] = dict(place, occupancy='Partiellement rempli')
            elif not any(r['place'] == name and r['balance'] for r in items.values()):
                places[token] = dict(place, occupancy='Vide')
    number = store['revision'] + 1
    event = dict(number=number, action=inv.ACTIONS[operation], identifier=identifier,
                 actor=actor, date=now, before=old, after=new, raw=raw,
                 amount=inv.fmt(amount), note=note)
    inv.require(store['journal'].insert(number, event), 'Conflit dans le journal.')
    store.update(revision=number, lists=lists, places=places)
    return event


def options(equipment, manager):
    allowed = ['issue', 'return'] if equipment else ['use']
    if manager:
        allowed += ['receive', 'count', 'retire']
    return [(op, inv.ACTIONS[op]) for op in allowed]


def presentation(row, today):
    values = dict(row)
    # Older records predate the optional acquisition/manufacture dates.
    # Supply display defaults on the detached dictionary only.
    for name, _label in inv.EQUIPMENT_FIELDS:
        values.setdefault(name, '')
    for name in ('acquired', 'manufactured'):
        values.setdefault(name, '')
    for k in ('initial', 'received', 'used', 'retired', 'issued', 'adjusted',
              'balance', 'minimum'):
        values[k] = inv.fmt(row[k])
    alerts = inv.alert(row, today)
    if row['balance'] and row['balance'] == row['minimum']:
        alerts = ['Seuil atteint' if a == 'Stock bas' else a for a in alerts]
    values.update(kind_label=inv.KINDS[row['kind']], critical=inv.LEVELS[row['level']],
                  warning=', '.join(alerts), urgent=not row['balance'] or not set(alerts).issubset({'Stock bas', 'Seuil atteint'}))
    return values


def describe_event(event):
    old, new = event['before'] or {}, event['after'] or {}
    details = inv.history_details(old, new)
    unit = new.get('unit', '')
    display_date = event['date']
    if len(display_date) == 19 and display_date[4:5] == display_date[7:8] == '-':
        display_date = '%s/%s/%s%s' % (display_date[8:10], display_date[5:7],
                                        display_date[:4], display_date[10:])

    def quantity(value):
        return ('%s %s' % (value, unit)).strip() if value else '—'
    return dict(event, details=details, unit=unit,
                previous=quantity(inv.fmt(old.get('balance'))),
                final=quantity(inv.fmt(new.get('balance'))),
                retained=quantity(event.get('amount')),
                article=new.get('name', '') if 'balance' in new else '',
                display_date=display_date)


class Inventory(BrowserView):
    template = ViewPageTemplateFile(str('templates/inventory.pt'))

    def __call__(self):
        from .journal_display import Display
        self.display = Display()
        role = access(self.context, allow_summary=True)
        if not role:
            raise Unauthorized('Inventory access denied')
        request = self.request
        self.manager = role == 'manage'
        self.summary_only = role == 'summary'
        if self.summary_only and (request.get('REQUEST_METHOD') != 'GET' or
                                  request.form.get('tab', 'list') != 'list' or
                                  'operation' in request.form):
            # A summary reader is authenticated. Return an explicit denial
            # instead of a Plone authentication challenge and its redirects.
            request.response.setStatus(403)
            request.response.setHeader('Cache-Control', 'private, no-store')
            request.response.setHeader('Content-Type', 'text/plain; charset=utf-8')
            return 'Inventory availability only.'
        self.url = to_text(self.context.absolute_url()) + '/@@trimeta-inventory'
        request.response.setHeader('Cache-Control', 'private, no-store')
        self.store = IAnnotations(self.context).get(STORE)
        if self.store is None:
            self.store = fresh()
        self.now = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        method = request.get('REQUEST_METHOD')
        if method == 'POST':
            CheckAuthenticator(request)
            point = transaction.savepoint(optimistic=True)
            try:
                return self.submit()
            except Exception as exc:
                try:
                    point.rollback()
                except Exception:
                    transaction.doom()
                    raise
                if not isinstance(exc, (inv.Refused, Invalid)):
                    raise
                IStatusMessage(request).addStatusMessage(
                    'Aucune écriture. ' + to_text(exc.args[0]), type='error')
                destination = self.url
                if request.form.get('operation') in ('location', 'remove'):
                    destination += '?tab=places'
                return request.response.redirect(destination, status=303)
        if method != 'GET':
            raise Unauthorized('Unsupported request')
        try:
            return self.render_page()
        except inv.Refused:
            request.response.setStatus(400)
            return 'Paramètres de consultation invalides.'

    def signature(self, scope):
        content = [self.context.absolute_url(), self.store['revision'], self.manager, scope]
        return str('inventory-v1-') + hashlib.sha256(
            json.dumps(content, ensure_ascii=True).encode('ascii')).hexdigest()

    def verify(self, token, scope):
        inv.require(isinstance(token, inv.string_types) and len(token) == 40
                    and token.isalnum() and all(ord(c) < 128 for c in token)
                    and AuthenticatorView(self.context, {
                        '_authenticator': str(token)
                    }).verify(extra=self.signature(scope)),
                    'Modèle périmé ou modifié. Actualisez la page.')

    def submit(self):
        form = self.request.form
        operation = form.get('operation')
        if operation in OPERATIONS + ('count', 'retire', 'receive'):
            scope = ['move', inv.code(form.get('code', ''))]
        elif operation == 'update':
            scope = ['edit', inv.code(form.get('code', ''))]
        elif operation == 'create':
            scope = [form.get('kind'), '']
        elif operation in ('location', 'remove'):
            target = inv.key(form.get('place', ''))
            existing = target in self.store['places']
            scope = ['places', target if existing else '']
            if not self.manager:
                raise Unauthorized('Inventory manager required')
            if existing and operation == 'location' and not form.get('editing'):
                raise inv.Refused('Cet emplacement existe déjà. Utilisez Modifier.')
            inv.require(operation != 'remove' or existing)
            if operation == 'remove':
                if not admin():
                    raise Unauthorized('Administrator required')
                reason = inv.clean(form.get('archive_reason', ''), True, 512)
                form = dict(form, note=reason)
        else:
            scope = ['list', '']
        self.verify(form.get('proof'), scope)
        actor = to_text(getSecurityManager().getUser().getId())
        if operation == 'export':
            return self.export()
        if operation == 'import':
            actions = self.batch(form.get('book'))
        else:
            actions = [(operation, form)]
        inv.require(actions, 'Aucun mouvement renseigné.')
        last = None
        for index, (action, payload) in enumerate(actions, 1):
            try:
                last = post_entry(self.store, action, payload, actor, self.manager, self.now)
                if operation == 'import':
                    log_change('stock', last['identifier'], last['action'], last['before'], last['after'])
                elif operation != 'remove':
                    log_change('stock', last['identifier'], last['action'], last['before'], last['after'], source=u'SENAITE')
                if operation == 'remove':
                    log_change('places', last['identifier'], u'Archivage', last['before'], {}, reason, u'SENAITE')
            except inv.Refused as exc:
                if operation == 'import':
                    raise inv.Refused('Mouvement %d. %s' % (index, exc.args[0]))
                raise
        IAnnotations(self.context)[STORE] = self.store
        if len(actions) == 1:
            message = '%s · %s — Enregistrement confirmé.' % (last['identifier'], last['action'])
            if last['after'] and 'balance' in last['after']:
                message += ' Disponible après opération : %s %s.' % (
                    inv.fmt(last['after']['balance']), last['after']['unit'])
        else:
            message = '%d mouvements enregistrés.' % len(actions)
        if last['raw'] and last['raw'].replace('.', ',') != last['amount']:
            message += ' Dernière quantité retenue : %s %s.' % (
                last['amount'], last['after']['unit'])
        IStatusMessage(self.request).addStatusMessage(message, type='info')
        destination = self.url + '?tab=places' if operation in ('location', 'remove') else self.url
        return self.request.response.redirect(destination, status=303)

    def selection(self):
        data = self.request.form
        kind = data.get('family', '')
        inv.require(not kind or kind in inv.KINDS)
        search = inv.key(data.get('search', ''))
        fields = inv.SUMMARY_SEARCH if self.summary_only else (
            ('code', 'name', 'lot', 'place', 'category', 'supplier')
            + tuple(field for field, _ in inv.EQUIPMENT_FIELDS))
        matches = []
        for item in self.store['items'].values():
            if item.get('archived') or (kind and item['kind'] != kind):
                continue
            if search and not any(search in inv.key(item.get(k, '')) for k in fields):
                continue
            matches.append(item)
        return matches

    def export(self):
        items = self.selection()
        inv.require(0 < len(items) <= 50, 'Filtrez la liste pour obtenir 1 à 50 fiches.')
        rows = [[r['code'], r['name'], r['lot'], r['place'], r['unit'],
                 inv.fmt(r['balance']), '', '', ''] for r in items]
        stamp = createToken(extra=self.signature(rows))
        header = [stamp, 'Stock', 'Trimeta', '', '', '', 'Choisir dans la liste', '', '']
        dropdowns = [(i, 7, [label for _, label in options(r['kind'] == 'equipment', self.manager)])
                     for i, r in enumerate(items, 3)]
        data = write_book([header, COLUMNS] + rows, [[7, 8, 9] for r in rows], dropdowns,
                          required=[[7, 8] for r in rows])
        response = self.request.response
        response.setHeader('Content-Type',
                           'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response.setHeader('Content-Disposition', 'attachment; filename="Stock.xlsx"')
        return data

    def batch(self, upload):
        inv.require(hasattr(upload, 'read'), 'Sélectionnez le classeur exporté.')
        rows = read_book(upload.read(MAX_BYTES+1))
        inv.require(rows[1] == COLUMNS and rows[0][6] in ('Choisir dans la liste', 'Code mouvement')
                    and rows[0][1:] == ['Stock', 'Trimeta', '', '', '', rows[0][6], '', ''])
        self.verify(rows[0][0], [row[:6]+['', '', ''] for row in rows[2:]])
        result = []
        for line, row in enumerate(rows[2:], 3):
            if not any(row[6:]):
                continue
            item = self.store['items'].get(row[0])
            inv.require(item, 'Article inconnu ligne %d.' % line)
            choices = options(item['kind'] == 'equipment', self.manager)
            # Pasting can bypass the Excel list. Resolve against current rights only.
            action = inv.movement_code(row[6], choices, line)
            inv.require(row[7].strip(), 'Ligne %d : renseignez la quantité en colonne H.' % line)
            result.append((action, dict(code=row[0], amount=row[7], note=row[8])))
        return result

    def render_page(self):
        form = self.request.form
        store = self.store
        self.version = store['revision']
        self.tabs = [('list', 'Inventaire'), ('places', 'Emplacements'),
                     ('journal', 'Journal des opérations')]
        if self.summary_only:
            self.tabs = [('list', 'Disponibilités')]
        if self.manager:
            self.tabs += [('supply', '+ Consommable'), ('equipment', '+ Matériel')]
        self.tab = form.get('tab', 'list')
        self.item = {}
        if self.tab in ('edit', 'move'):
            self.item = store['items'].get(inv.code(form.get('code', '')))
            if not self.item or self.item.get('archived') or (self.tab == 'edit' and not self.manager):
                raise Unauthorized('Inventory management required')
        elif self.tab not in dict(self.tabs):
            raise Unauthorized('Unknown inventory view')
        target = self.item.get('code', '')
        self.selected_place = {}
        if self.tab == 'places':
            target = inv.key(form.get('edit_place', ''))
            if target:
                inv.require(self.manager and target in store['places'])
                self.selected_place = store['places'][target]
        self.proof = None if self.summary_only else createToken(extra=self.signature([self.tab, target]))
        self.kind = self.item.get('kind', self.tab)
        self.title = inv.KINDS.get(self.kind, '')
        self.suggestions = dict(inv.DEFAULTS)
        self.suggestions.update(store['lists'])
        if self.summary_only:
            self.suggestions = {}
        self.test_states = inv.TEST_STATES
        self.form_title = {'move': 'Enregistrer un mouvement',
                           'edit': 'Modifier la fiche',
                           'supply': 'Nouveau consommable',
                           'equipment': 'Nouveau matériel'}.get(self.tab, self.title)
        self.identity_details = [('supplier', 'Fournisseur'), ('pack', 'Conditionnement'),
                                 ('acquired', 'Acquisition'), ('manufactured', 'Fabrication'),
                                 ('expiry', 'Péremption'), ('note', 'Observation')]
        self.identity_details.extend(inv.EQUIPMENT_FIELDS)
        self.quantity_details = [('initial', 'Stock initial'), ('received', 'Entrées'),
                                 ('used', 'Consommation'), ('issued', 'En service'),
                                 ('retired', 'Rebut'), ('adjusted', 'Écart cumulé')]
        equipment = self.kind == 'equipment'
        self.fields = [
            ('name', 'Désignation', '', True),
            ('category', 'Type de matériel' if equipment else 'Type de consommable', self.kind, True),
            ('lot', 'Numéro de série' if equipment else 'Numéro de lot', '', False),
            ('supplier', 'Fournisseur', '', False),
            ('condition', 'État', 'condition', True),
            ('pack', 'Conditionnement', 'pack', False)]
        if equipment:
            self.fields.extend((key, label, key if key == 'test_function' else '', False)
                               for key, label in inv.EQUIPMENT_FIELDS if key != 'test_status')
        self.levels = list(sorted(inv.LEVELS.items()))
        self.moves = options(self.kind == 'equipment', self.manager)
        self.places = sorted(store['places'].values(),
                             key=lambda r: (len(r['name']), r['name']))
        if self.tab == 'places':
            counts = {}
            for row in store['items'].values():
                token = inv.key(row['place'])
                counts[token] = counts.get(token, 0) + 1
            self.places = [dict(loc, articles=counts.get(inv.key(loc['name']), 0))
                           for loc in self.places]
            self.can_remove = bool(admin() and target and not counts.get(target))
        self.family = form.get('family', '')
        self.search = inv.clean(form.get('search', ''))
        self.rows = []
        self.history = []
        self.total = self.low = self.critical = 0
        number = inv.clean(form.get('page', '1'), limit=7)
        self.page = int(number) if number and number.isdecimal() else 1
        inv.require(1 <= self.page <= 1000000)
        start = (self.page-1) * 50
        if self.tab == 'list':
            items = self.selection()
            self.total = len(items)
            if self.summary_only:
                self.rows = [inv.availability(r, self.now[:10]) for r in items[start:start+50]]
                self.pages = max(1, (self.total + 49) // 50)
                self.instrument_uid = ''
                self.exact = False
                return self.template()
            self.low = sum(0 < r['balance'] <= r['minimum'] for r in items)
            self.empty_count = sum(not r['balance'] for r in items)
            self.critical = sum(r['level'] == 'required' for r in items)
            self.supplies = sum(r['kind'] == 'supply' for r in items)
            self.at_limit = sum(0 < r['balance'] == r['minimum'] for r in items)
            self.critical_empty = sum(not r['balance'] and r['level'] == 'required' for r in items)
            self.rows = [dict(presentation(r, self.now[:10]),
                              instrument=instrument_details(self.context, r))
                         for r in items[start:start+50]]
        self.instrument_uid = ''
        self.instrument_title = ''
        self.instrument_options = []
        if self.tab == 'edit' and equipment and not self.item.get('instrument_uid'):
            if self.item['unit'] == 'Pièce(s)' and self.item['balance'] + self.item['issued'] == 1:
                linked = set(row.get('instrument_uid') for row in store['items'].values())
                for brain in api.search({'portal_type': 'Instrument'}, catalog=SETUP_CATALOG):
                    obj = api.get_object(brain)
                    uid = api.get_uid(obj)
                    if uid not in linked and getSecurityManager().checkPermission('View', obj):
                        self.instrument_options.append(dict(uid=uid, title=obj.Title()))
                self.instrument_options.sort(key=lambda row: (row['title'], row['uid']))
        self.exact = False
        if self.tab == 'journal':
            self.exact = form.get('exact') == '1' and bool(self.search)
            journal = store['journal']
            uid = form.get('instrument_uid', '')
            if uid:
                obj = readable_instrument(uid)
                self.instrument_uid = inv.instrument_uid(uid)
                self.instrument_title = obj.Title()
                keys = [n for n in reversed(journal.keys())
                        if inv.instrument_event(journal[n], self.instrument_uid)]
                self.total = len(keys)
                indices = keys[start:start+50]
            elif self.search:
                if self.exact:
                    code = inv.code(self.search)
                    keys = [n for n in reversed(journal.keys())
                            if (journal[n]['after'] or {}).get('code') == code]
                else:
                    from .journal_display import normalized
                    term = normalized(self.search)
                    keys = [n for n in reversed(journal.keys())
                            if any(term in normalized(value) for value in (
                                journal[n]['identifier'], journal[n]['action'],
                                journal[n]['actor'], (journal[n]['after'] or {}).get('name', ''),
                                self.display.person(journal[n]['actor'])))]
                self.total = len(keys)
                indices = keys[start:start+50]
            else:
                self.total = len(journal)
                end = self.total-start
                indices = range(end, max(0, end-50), -1)
            self.history = [describe_event(journal[n]) for n in indices]
        self.pages = max(1, (self.total + 49) // 50)
        if self.item:
            self.item = presentation(self.item, self.now[:10])
        return self.template()
