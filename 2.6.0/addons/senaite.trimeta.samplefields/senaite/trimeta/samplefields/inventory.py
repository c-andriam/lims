# -*- coding: utf-8 -*-
"""Manual inventory. The caller persists each validated transition atomically."""
from __future__ import unicode_literals

import datetime
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP

from senaite.trimeta.samplefields.compat import string_types

def stock_role(roles, actor, allow_summary=False):
    """N3. Only the inventory listing opts in to availability-only access."""
    roles = set(roles)
    if (not actor or 'Authenticated' not in roles or
            roles.intersection({'Client', 'ClientGuest', 'Anonymous', 'RegulatoryInspector'})):
        return None
    if roles.intersection({'Manager', 'LabManager', 'StockManager'}):
        return 'manage'
    if 'Analyst' in roles:
        return 'operate'
    if allow_summary and roles.intersection({'LabClerk', 'Verifier', 'Publisher'}):
        return 'summary'
    return None


SUMMARY_SEARCH = ('code', 'name', 'category')


def availability(row, today):
    """Return only the fields the internal consultation screen publishes."""
    return dict(code=row['code'], name=row['name'], category=row['category'],
                family=KINDS[row['kind']], balance=fmt(row['balance']),
                unit=row['unit'], warning=', '.join(alert(row, today)))


KINDS = {'supply': 'Consommable', 'equipment': 'Matériel'}
ACTIONS = {'create': 'Création', 'update': 'Fiche / déplacement',
           'receive': 'Entrée', 'use': 'Consommation', 'count': 'Inventaire physique',
           'issue': 'Mise à disposition', 'return': 'Retour', 'retire': 'Réforme / rebut',
           'location': 'Emplacement', 'remove': 'Retrait emplacement'}
LEVELS = {'required': 'Critique · obligatoire', 'optional': 'Non critique · facultatif'}
EQUIPMENT_FIELDS = (('brand', 'Marque'), ('reference', 'Référence'),
                    ('specifics', 'Spécificités'), ('test_function', 'Fonction liée aux essais'),
                    ('test_status', 'État pour les essais'))
TEST_STATES = ('OK', 'Acceptable', 'NOK')
DEFAULTS = {
    'test_function': ('Pesage', 'Extraction', 'Condition ambiante', 'Mesure TH', 'HPLC'),
    'supply': ('Liquide', 'Solide'), 'equipment': (),
    'unit': ('L', 'Pièce(s)', 'Paquet(s)', 'mL', 'kg', 'g', 'Boîte(s)'),
    'condition': ('Excellent', 'Très bon', 'Bon', 'Moyen', 'Mauvais', 'Non utilisable'),
    'pack': ('Emballage', 'Flacon', 'Bidon', 'Sachet', 'Boîte', 'Vrac'),
    'occupancy': ('Vide', 'Partiellement rempli', 'Plein', 'Indisponible'),
}
LIMIT = Decimal('999999999999.999999')
ZERO = Decimal(0)


class Refused(ValueError):
    pass


def require(ok, message='Valeur invalide.'):
    if not ok:
        raise Refused(message)


def clean(raw, required=False, limit=100):
    require(isinstance(raw, string_types))
    text = raw.decode('utf8') if isinstance(raw, bytes) else raw
    text = unicodedata.normalize('NFKC', ' '.join(text.split()))
    require(not required or text, 'Renseignez les champs obligatoires.')
    require(len(text) <= limit and not any(
        unicodedata.category(c).startswith('C') for c in text),
        'Texte trop long ou caractère interdit.')
    return text


def key(raw):
    return ''.join(c for c in unicodedata.normalize('NFKD', clean(raw).lower())
                   if not unicodedata.combining(c))


def movement_code(raw, choices, line):
    token = key(raw)
    require(token, 'Ligne %d : choisissez un mouvement en colonne G.' % line)
    for action, label in choices:
        if token in (action, key(label)):
            return action
    raise Refused('Ligne %d : mouvement interdit ou inconnu. Choix possibles : %s.' %
                  (line, ', '.join(label for _, label in choices)))


def code(raw):
    value = clean(raw, True, 48).upper()
    require(re.match(r'^[A-Z0-9][A-Z0-9._-]{0,47}\Z', value),
            'Code attendu en lettres, chiffres, point, tiret ou tiret bas.')
    return value


def locations():
    names = ['Placard %d' % i for i in range(1, 13)] + ['Paillasse', 'Salle de stock']
    return {key(n): dict(name=n, occupancy='Vide', note='') for n in names}


def choice(lists, group, raw):
    text = clean(raw, True, 64)
    token = key(text)
    if group == 'unit':
        token = {'litre': 'l', 'litres': 'l', 'litre(s)': 'l',
                 'piece': 'piece(s)', 'pieces': 'piece(s)',
                 'paquet': 'paquet(s)', 'paquets': 'paquet(s)'}.get(token, token)
    if group == 'supply' and token == 'liquid':
        token = 'liquide'
    options = lists.get(group, DEFAULTS[group])
    require(token and token != 'autre', 'Précisez le nouveau libellé.')
    for existing in options:
        if key(existing) == token:
            return existing
    lists[group] = options + (text,)
    return text


def quantity(raw, unit):
    text = clean(raw, True, 19)
    require(re.match(r'^[0-9]{1,12}(?:[.,][0-9]{1,6})?\Z', text),
            'Quantité positive ou nulle, au plus six décimales.')
    number = Decimal(text.replace(',', '.'))
    if unit == 'L':
        number = (number * 2).to_integral_value(rounding=ROUND_HALF_UP) / 2
        require(number <= LIMIT, 'Quantité arrondie hors limite.')
    if unit in ('Pièce(s)', 'Paquet(s)', 'Boîte(s)'):
        require(number == int(number), 'Un nombre entier est requis pour cette unité.')
    require(not text.strip('0.,') or number > 0,
            'Quantité inférieure au pas de mesure.')
    return number


def fmt(number):
    if number is None:
        return ''
    value = format(number, 'f')
    if '.' in value:
        value = value.rstrip('0').rstrip('.')
    return value.replace('.', ',')


def variation(before, after, field):
    """Compare recorded decimals, never the raw entry or the current stock."""
    if (before.get(field) is None or after.get(field) is None or
            not before.get('unit') or before['unit'] != after.get('unit')):
        return dict(text='—', style='stock-neutral')
    delta = after[field] - before[field]
    style = 'stock-up' if delta > ZERO else 'stock-down' if delta < ZERO else 'stock-neutral'
    return dict(text=('%s%s %s' % ('+' if delta > ZERO else '', fmt(delta),
                                    before['unit'])), style=style)


def instrument_uid(raw):
    value = clean(raw, True, 32)
    require(re.match(r'^[a-fA-F0-9]{32}\Z', value),
            'Identifiant équipement invalide.')
    return value.lower()


def link_instrument(row, items, uid):
    """Rattachement explicite, univoque et sans modification du passe."""
    uid = instrument_uid(uid)
    require(row['kind'] == 'equipment' and row['unit'] == 'Pièce(s)'
            and row['balance'] + row['issued'] == 1,
            'Le rattachement exige un matériel individuel.')
    require(not row.get('instrument_uid') or row['instrument_uid'] == uid,
            'Un rattachement existant ne peut pas être remplacé.')
    require(not any(other.get('instrument_uid') == uid and other['code'] != row['code']
                    for other in items.values()), 'Équipement déjà rattaché.')
    return dict(row, instrument_uid=uid)


def instrument_event(event, uid):
    """Seuls les mouvements portant effectivement le lien sont attribues."""
    return (event.get('after') or {}).get('instrument_uid') == uid


def history_details(before, after):
    """Build read-only field comparisons from an inventory event."""
    old, new = before or {}, after or {}
    record = new or old
    fields = [('name', 'Emplacement'), ('occupancy', 'Remplissage')]
    quantities = []
    if 'kind' in record:
        equipment = record['kind'] == 'equipment'
        fields = [('code', 'Code article'), ('name', 'Désignation'), ('kind', 'Famille'),
                  ('category', 'Type'), ('lot', 'Numéro de série' if equipment else 'Numéro de lot'),
                  ('supplier', 'Fournisseur'), ('pack', 'Conditionnement'),
                  ('place', 'Emplacement'), ('condition', 'État'), ('level', 'Criticité'),
                  ('acquired', 'Acquisition')]
        if equipment:
            fields.extend(EQUIPMENT_FIELDS)
        else:
            fields.append(('manufactured', 'Fabrication'))
        fields.extend([('expiry', 'Péremption'), ('unit', 'Unité de mesure')])
        if old.get('instrument_uid') or new.get('instrument_uid'):
            fields.append(('instrument_uid', 'UID équipement'))
        quantities = [('balance', 'Disponible'), ('initial', 'Stock initial'),
                      ('received', 'Entrées cumulées'),
                      ('issued', 'En service') if equipment else ('used', 'Consommation cumulée'),
                      ('retired', 'Rebut cumulé'), ('adjusted', 'Écart cumulé'),
                      ('minimum', 'Seuil d’alerte')]
    fields.append(('note', 'Observation de la fiche'))

    def display(row, field, numeric):
        value = row.get(field)
        if value is None or value == '':
            return '—'
        if numeric:
            return ('%s %s' % (fmt(value), row.get('unit', ''))).strip()
        if field in ('expiry', 'acquired', 'manufactured'):
            return '/'.join(reversed(value.split('-')))
        return {'level': LEVELS, 'kind': KINDS}.get(field, {}).get(value, value)

    def compare(field, label, numeric=False):
        return dict(label=label, previous=display(old, field, numeric),
                    final=display(new, field, numeric),
                    changed=bool(old and new and old.get(field, '') != new.get(field, '')),
                    delta=variation(old, new, field) if numeric else None)

    return dict(fields=[compare(k, title) for k, title in fields],
                quantities=[compare(k, title, True) for k, title in quantities],
                delta=variation(old, new, 'balance'))


def alert(row, today):
    result = []
    if row['balance'] <= row['minimum']:
        result.append('Rupture' if not row['balance'] else 'Stock bas')
    if row['condition'] == 'Non utilisable' or row.get('test_status') == 'NOK':
        result.append('Non utilisable')
    if row['expiry'] and row['expiry'] < today:
        result.append('Périmé')
    return result


def place_change(action, data, places, rows, lists, note):
    name = clean(data.get('place', ''), True, 64)
    token = key(name)
    require(token)
    old = places.get(token)
    in_use = any(key(r['place']) == token for r in rows.values())
    if action == 'remove':
        require(old and not in_use, 'Emplacement absent ou encore affecté à une fiche.')
        return token, old, None
    state = choice(lists, 'occupancy', data.get('occupancy', ''))
    if state == 'Vide':
        require(not any(key(r['place']) == token and r['balance'] > 0
                        for r in rows.values()), 'Il reste du stock à cet emplacement.')
    return token, old, dict(name=old['name'] if old else name, occupancy=state, note=note)


def stock_date(value, label):
    """Optional ISO civil date, shared by inventory date fields."""
    value = clean(value)
    if value:
        try:
            date = datetime.datetime.strptime(value, '%Y-%m-%d').date()
            require(date.isoformat() == value)
        except ValueError:
            raise Refused('Date de %s invalide.' % label)
    return value


def reagent_evidence(event):
    """Detached snapshot of a recorded supply lot, regardless of category.

    The caller must resolve and authorize the event from the actual stock
    journal. This is not a stock movement or proof of use.
    """
    row = event.get('after') or {}
    require(row.get('kind') == 'supply' and row.get('code') == event.get('identifier'),
            'Le mouvement ne référence pas un consommable.')
    require(row.get('lot'), 'Numéro de lot requis.')
    revision = event.get('number')
    require(type(revision) is int and revision > 0, 'Révision invalide.')
    return dict(stock_code=row['code'], stock_revision=revision,
                name=row['name'], category=row['category'], lot=row['lot'],
                supplier=row.get('supplier', ''),
                manufactured=row.get('manufactured', ''),
                expiry=row.get('expiry', ''), acquired=row.get('acquired', ''))


def current_reagent_events(store):
    """Resolve eligible current lot versions from the authoritative journal.

    No category whitelist and no client-supplied stock metadata. The journal
    stays the source of revisions; legacy articles need no migration.
    """
    if store is None:
        return {}
    latest = {}
    for event in store['journal'].values():
        row = event.get('after') or {}
        code = event.get('identifier')
        if row.get('kind') != 'supply' or row.get('code') != code:
            continue
        number = event.get('number')
        if code not in latest or number > latest[code]['number']:
            latest[code] = event
    return {event['number']: event for code, event in latest.items()
            if event['after'] == store['items'].get(code)
            and not event['after'].get('archived')
            and event['after'].get('lot')
            and event['after'].get('condition') != 'Non utilisable'}


def active_reagent_links(history):
    """Reconstruct active associations without rewriting past evidence."""
    active = {}
    for entry in history:
        if entry['action'] == 'link':
            active[entry['number']] = entry
        elif entry['action'] == 'revoke':
            require(entry['target'] in active, 'Historique incohérent.')
            del active[entry['target']]
        else:
            raise Refused('Historique incohérent.')
    return [dict(active[n], evidence=dict(active[n]['evidence'])) for n in sorted(active)]


def link_reagent(history, store, revision, used_on, today, actor, timestamp):
    """Prepare a new sample association; never perform a stock movement."""
    require(type(revision) is int and revision > 0, 'Révision de stock invalide.')
    event = current_reagent_events(store).get(revision)
    require(event is not None, 'Lot absent, inutilisable ou révision périmée.')
    evidence = reagent_evidence(event)
    used_on = stock_date(used_on, 'référence')
    today = stock_date(today, 'contrôle')
    require(used_on and today and used_on <= today, 'Date de référence obligatoire et non future.')
    for field in ('manufactured', 'acquired', 'expiry'):
        evidence[field] = stock_date(evidence[field], field)
    require(not evidence['manufactured'] or evidence['manufactured'] <= used_on,
            'Date de référence antérieure à la fabrication.')
    require(not evidence['acquired'] or evidence['acquired'] <= used_on,
            'Date de référence antérieure à l’acquisition.')
    require(not evidence['expiry'] or used_on <= evidence['expiry'],
            'Lot périmé à la date de référence.')
    require(not any(row['evidence']['stock_code'] == evidence['stock_code']
                    and row['evidence']['lot'] == evidence['lot']
                    for row in active_reagent_links(history)), 'Ce lot est déjà associé.')
    entry = dict(number=len(history)+1, action='link', evidence=evidence,
                 used_on=used_on, actor=clean(actor, True, 256),
                 timestamp=clean(timestamp, True, 32))
    return tuple(history) + (entry,)


def revoke_reagent(history, number, reason, actor, timestamp):
    """Append an explicit correction rather than erase an association."""
    require(type(number) is int and any(row['number'] == number
            for row in active_reagent_links(history)), 'Association active introuvable.')
    entry = dict(number=len(history)+1, action='revoke', target=number,
                 reason=clean(reason, True, 512), actor=clean(actor, True, 256),
                 timestamp=clean(timestamp, True, 32))
    return tuple(history) + (entry,)


def describe(row, data, places, lists):
    kind = row['kind']
    level = data.get('level')
    require(level in LEVELS, 'Sélectionnez la criticité.')
    place = places.get(key(data.get('place', '')))
    require(place, 'Choisissez un emplacement enregistré.')
    if place['name'] != row.get('place'):
        require(place['occupancy'] not in ('Plein', 'Indisponible'),
                'Emplacement plein ou indisponible.')
    expiry = stock_date(data.get('expiry', row.get('expiry', '')), 'péremption')
    acquired = stock_date(data.get('acquired', row.get('acquired', '')), 'acquisition')
    manufactured = stock_date(data.get('manufactured', row.get('manufactured', '')), 'fabrication')
    require(kind == 'supply' or not manufactured, 'Date de fabrication réservée aux consommables.')
    require(not manufactured or not expiry or manufactured <= expiry,
            'La péremption ne peut pas précéder la fabrication.')
    require(not manufactured or not acquired or manufactured <= acquired,
            'L’acquisition ne peut pas précéder la fabrication.')
    for field, label in EQUIPMENT_FIELDS:
        if field not in data:
            continue
        require(kind == 'equipment', 'Champ réservé au matériel : ' + label)
        value = clean(data[field])
        if field == 'test_status':
            require(not value or value in TEST_STATES, 'État pour les essais invalide.')
            require(value or not row.get(field), 'Précisez le nouvel état pour les essais.')
        elif field == 'test_function' and value:
            value = choice(lists, field, value)
        row[field] = value
    row.update(name=clean(data.get('name', ''), True),
               category=choice(lists, kind, data.get('category', '')),
               condition=choice(lists, 'condition', data.get('condition', '')),
               pack=choice(lists, 'pack', data['pack']) if data.get('pack') else '',
               level=level, place=place['name'], expiry=expiry,
               acquired=acquired, manufactured=manufactured,
               lot=clean(data.get('lot', '')), supplier=clean(data.get('supplier', '')),
               minimum=quantity(data.get('minimum') or '0', row['unit']))


def change(action, old, data, lists, places, today):
    row = dict(old or {})
    if action == 'create':
        require(not old, 'Code déjà utilisé.')
        require(data.get('kind') in KINDS)
        row.update(code=code(data.get('code', '')), kind=data['kind'],
                   unit=choice(lists, 'unit', data.get('unit', '')),
                   received=ZERO, used=ZERO, adjusted=ZERO, issued=ZERO, retired=ZERO)
    else:
        require(old, 'Fiche introuvable.')
        for attr in ('kind', 'unit'):
            require(attr not in data or data[attr] == old[attr], 'Type ou unité verrouillé.')
    if action in ('create', 'update'):
        describe(row, data, places, lists)
    if action == 'update':
        return row, None
    if row.get('instrument_uid'):
        require(action != 'receive', 'Un équipement individuel ne peut pas être réapprovisionné.')
    amount = quantity(data.get('amount', ''), row['unit'])
    require(amount or action in ('count', 'create'), 'Quantité nulle interdite.')
    equipment = row['kind'] == 'equipment'
    if action in ('use', 'issue'):
        require(action == ('issue' if equipment else 'use'), 'Mouvement incompatible.')
        require(not any(a in ('Périmé', 'Non utilisable') for a in alert(row, today)),
                'Article périmé ou non utilisable.')
    if action == 'create':
        row['initial'] = row['balance'] = amount
    elif action == 'receive':
        require(places[key(row['place'])]['occupancy'] not in ('Plein', 'Indisponible'),
                'Emplacement plein ou indisponible.')
        row['received'] += amount
        row['balance'] += amount
    elif action == 'count':
        row['adjusted'] += amount - row['balance']
        row['balance'] = amount
    elif action == 'return':
        require(equipment and amount <= row['issued'], 'Retour supérieur au matériel sorti.')
        row['issued'] -= amount
        row['balance'] += amount
    else:
        counter = {'use': 'used', 'issue': 'issued', 'retire': 'retired'}.get(action)
        require(counter)
        row[counter] += amount
        row['balance'] -= amount
    require(ZERO <= row['balance'] <= LIMIT, 'Stock insuffisant ou capacité dépassée.')
    if row.get('instrument_uid'):
        require(row['balance'] + row['issued'] <= 1,
                'Un équipement individuel ne peut pas représenter plusieurs pièces.')
    require(row['balance'] == row['initial'] + row['received'] + row['adjusted']
            - row['used'] - row['issued'] - row['retired'], 'Écart de stock.')
    return row, amount
