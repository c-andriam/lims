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

from .. import inventory as inv
from ..compat import to_text
from .sample_book import MAX_BYTES, Invalid, read_book, write_book

STORE = 'senaite.trimeta.inventory.v1'
MANAGERS = {'Manager', 'LabManager', 'StockManager'}
OPERATORS = {'Analyst'}
OPERATIONS = ('use', 'issue', 'return')
COLUMNS = ['Code', 'Article', 'Lot', 'Emplacement', 'Unité', 'Disponible',
           'Mouvement', 'Quantité', 'Observation']


def access(site):
    user = getSecurityManager().getUser()
    roles = set(user.getRolesInContext(site))
    if (not user.getId() or 'Authenticated' not in roles or
            roles.intersection({'Client', 'ClientGuest', 'Anonymous', 'RegulatoryInspector'})):
        return None
    if MANAGERS.intersection(roles):
        return 'manage'
    if OPERATORS.intersection(roles):
        return 'operate'
    return None


def fresh():
    return PersistentMapping(dict(revision=0, items=OOBTree(), journal=OOBTree(),
                                  places=inv.locations(), lists=dict(inv.DEFAULTS)))


def post_entry(store, operation, form, actor, manager, now):
    if not manager and operation not in OPERATIONS:
        raise Unauthorized('Inventory manager required')
    inv.require(operation in inv.ACTIONS)
    inv.require(not set(form).intersection({
        'balance', 'initial', 'adjusted', 'used', 'received', 'issued', 'retired',
        'actor', 'revision', 'journal'}), 'Champ protégé.')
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
        new, amount = inv.change(operation, old, form, lists, places, now[:10])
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
    for k in ('initial', 'received', 'used', 'retired', 'issued', 'adjusted',
              'balance', 'minimum'):
        values[k] = inv.fmt(row[k])
    values.update(kind_label=inv.KINDS[row['kind']], critical=inv.LEVELS[row['level']],
                  warning=', '.join(inv.alert(row, today)))
    return values


def describe_event(event):
    old, new = event['before'] or {}, event['after'] or {}
    labels = dict(name='Désignation', place='Lieu', category='Type', pack='Conditionnement',
                  level='Criticité', condition='État', supplier='Fournisseur',
                  minimum='Seuil', expiry='Péremption', lot='Lot / série', occupancy='Occupation')
    changes = []
    for k in sorted(labels):
        if k in new and new.get(k) != old.get(k):
            values = [r.get(k, '') for r in (old, new)]
            if k == 'level':
                values = [inv.LEVELS.get(v, '') for v in values]
            changes.append('%s %s → %s' % (labels[k], values[0], values[1]))
    return dict(event, changes=' · '.join(changes), unit=new.get('unit', ''),
                previous=inv.fmt(old.get('balance')), final=inv.fmt(new.get('balance')))


class Inventory(BrowserView):
    template = ViewPageTemplateFile(str('templates/inventory.pt'))

    def __call__(self):
        role = access(self.context)
        if not role:
            raise Unauthorized('Inventory access denied')
        request = self.request
        self.manager = role == 'manage'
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
                return request.response.redirect(self.url, status=303)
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
            scope = ['places', '']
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
            except inv.Refused as exc:
                if operation == 'import':
                    raise inv.Refused('Mouvement %d. %s' % (index, exc.args[0]))
                raise
        IAnnotations(self.context)[STORE] = self.store
        message = '%d opération(s) enregistrée(s).' % len(actions)
        if last['raw'] and last['raw'].replace('.', ',') != last['amount']:
            message += ' Dernière quantité retenue : %s %s.' % (
                last['amount'], last['after']['unit'])
        IStatusMessage(self.request).addStatusMessage(message, type='info')
        return self.request.response.redirect(self.url, status=303)

    def selection(self):
        data = self.request.form
        kind = data.get('family', '')
        inv.require(not kind or kind in inv.KINDS)
        search = inv.key(data.get('search', ''))
        matches = []
        for item in self.store['items'].values():
            if kind and item['kind'] != kind:
                continue
            if search and not any(search in inv.key(item[k]) for k in
                                  ('code', 'name', 'lot', 'place', 'category', 'supplier')):
                continue
            matches.append(item)
        return matches

    def export(self):
        items = self.selection()
        inv.require(0 < len(items) <= 50, 'Filtrez la liste pour obtenir 1 à 50 fiches.')
        rows = [[r['code'], r['name'], r['lot'], r['place'], r['unit'],
                 inv.fmt(r['balance']), '', '', ''] for r in items]
        stamp = createToken(extra=self.signature(rows))
        header = [stamp, 'Stock', 'Trimeta', '', '', '', 'Code mouvement', '', '']
        data = write_book([header, COLUMNS] + rows, [[7, 8, 9] for r in rows])
        response = self.request.response
        response.setHeader('Content-Type',
                           'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response.setHeader('Content-Disposition', 'attachment; filename="Stock.xlsx"')
        return data

    def batch(self, upload):
        inv.require(hasattr(upload, 'read'), 'Sélectionnez le classeur exporté.')
        rows = read_book(upload.read(MAX_BYTES+1))
        inv.require(rows[1] == COLUMNS and rows[0][1:] == [
            'Stock', 'Trimeta', '', '', '', 'Code mouvement', '', ''])
        self.verify(rows[0][0], [row[:6]+['', '', ''] for row in rows[2:]])
        result = []
        for line, row in enumerate(rows[2:], 3):
            if not any(row[6:]):
                continue
            action = inv.key(row[6])
            item = self.store['items'].get(row[0])
            inv.require(item and action in dict(options(item['kind'] == 'equipment', self.manager))
                        and row[7], 'Mouvement ou quantité invalide ligne %d.' % line)
            result.append((action, dict(code=row[0], amount=row[7], note=row[8])))
        return result

    def render_page(self):
        form = self.request.form
        store = self.store
        self.version = store['revision']
        self.tabs = [('list', 'Inventaire'), ('places', 'Emplacements'),
                     ('journal', 'Journal des opérations')]
        if self.manager:
            self.tabs += [('supply', '+ Consommable'), ('equipment', '+ Matériel')]
        self.tab = form.get('tab', 'list')
        self.item = {}
        if self.tab in ('edit', 'move'):
            self.item = store['items'].get(inv.code(form.get('code', '')))
            if not self.item or (self.tab == 'edit' and not self.manager):
                raise Unauthorized('Inventory management required')
        elif self.tab not in dict(self.tabs):
            raise Unauthorized('Unknown inventory view')
        self.proof = createToken(extra=self.signature([self.tab, self.item.get('code', '')]))
        self.kind = self.item.get('kind', self.tab)
        self.title = inv.KINDS.get(self.kind, '')
        self.suggestions = store['lists']
        self.form_title = {'move': 'Enregistrer un mouvement',
                           'edit': 'Modifier la fiche',
                           'supply': 'Nouveau consommable',
                           'equipment': 'Nouveau matériel'}.get(self.tab, self.title)
        self.identity_details = [('supplier', 'Fournisseur'), ('pack', 'Conditionnement'),
                                 ('expiry', 'Péremption'), ('note', 'Observation')]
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
        self.levels = list(sorted(inv.LEVELS.items()))
        self.moves = options(self.kind == 'equipment', self.manager)
        self.places = sorted(store['places'].values(),
                             key=lambda r: (len(r['name']), r['name']))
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
            self.low = sum(r['balance'] <= r['minimum'] for r in items)
            self.critical = sum(r['level'] == 'required' for r in items)
            self.rows = [presentation(r, self.now[:10]) for r in items[start:start+50]]
        if self.tab == 'journal':
            journal = store['journal']
            if self.search:
                keys = [n for n in reversed(journal.keys()) if inv.key(self.search) in
                        inv.key(journal[n]['identifier'])]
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
