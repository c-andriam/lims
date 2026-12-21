# -*- coding: utf-8 -*-
"""Read-only presentation of operational records. Stored timestamps stay in UTC."""
from __future__ import unicode_literals
import datetime
import json
import re
import unicodedata
try:
    from urllib.parse import urlencode
except ImportError:
    from urllib import urlencode

from ..compat import to_text

UID = re.compile(r'^[0-9a-fA-F]{32}\Z')
STATES = dict(sample_due='Échantillon dû', sample_received='Reçu',
              to_be_verified='À vérifier', verified='Vérifié', published='Publié',
              cancelled='Annulé', rejected='Rejeté', invalid='Invalide',
              active='Actif', inactive='Inactif', unassigned='Non assigné',
              assigned='Assigné', stored='Stocké', prepublished='Prépublié',
              effective='Efficace', ineffective='Inefficace')
ACTIONS = dict(publish='Publication', republish='Republication',
               prepublish='Prépublication', verify='Vérification technique',
               multi_verify='Vérification technique', submit='Soumission des résultats',
               receive='Réception', sample='Prélèvement', reject='Rejet',
               retract='Retrait', cancel='Annulation', deactivate='Archivage',
               activate='Réactivation', invalidate='Invalidation', store='Mise en stock',
               assign='Attribution', unassign='Retrait d’attribution', retest='Nouvelle analyse')


def local_iso(value):
    raw = to_text(value)
    try:
        stamp = datetime.datetime.strptime(raw[:19].replace('T', ' '), '%Y-%m-%d %H:%M:%S')
        return to_text((stamp + datetime.timedelta(hours=3)).strftime('%Y-%m-%d %H:%M:%S'))
    except (ValueError, OverflowError):
        return raw


def local_date(value):
    iso = local_iso(value)
    if len(iso) != 19 or iso[4:5] != '-':
        return iso or '—'
    return iso[8:10] + '/' + iso[5:7] + '/' + iso[:4] + iso[10:]


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFD', to_text(value).lower())
                   if not unicodedata.combining(c))


def operation(item, edition):
    action = to_text(item['action'])
    if action.startswith('Changement d’état · '):
        return ACTIONS.get(action.split(' · ', 1)[1], 'Changement d’état')
    if item['kind'] == 'ARReport' and action == 'Création':
        if edition and not edition.endswith('-1'):
            return 'Régénération du certificat'
        return 'Génération du certificat'
    return action


def readable(key, value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
    if isinstance(value, bool):
        return 'Oui' if value else 'Non'
    text = to_text(value)
    if key in ('state', 'outcome'):
        return STATES.get(text, text) or '—'
    if key == 'Result' and re.match(r'^-?[0-9]+\.[0-9]+$', text):
        return text.replace('.', ',')
    return text or '—'


def changes(before, after, labels):
    result = []
    for key in sorted(set(before) | set(after)):
        if key == 'path' or (key in before and key in after and before[key] == after[key]):
            continue
        old, new = readable(key, before.get(key)), readable(key, after.get(key))
        label = labels.get(key, key)
        if key == 'Result':
            label = 'Résultat'
        result.append(dict(label=label, old=old, new=new, field=key))
    return result


def certificate_details(item, ref, actor):
    """Describe generation only. Publication and delivery are separate events."""
    if item['kind'] != 'ARReport' or item['action'] != 'Création':
        return []
    edition = ref.get('edition') or ''
    language = {'EN': 'Anglais', 'FR': 'Français'}.get(edition.partition('-')[0])
    pairs = [('Référence du rapport', ref.get('code')),
             ('Échantillon', ref.get('ref')), ('Client', ref.get('client')),
             ('Édition', edition), ('Langue', language),
             ('Généré par', actor), ('Génération (UTC+3)', local_date(item['date']))]
    return [dict(label=label, value=value or '—') for label, value in pairs]


def summary(rows, edition):
    if edition:
        return edition + (' · Français' if edition.startswith('FR-') else ' · Anglais')
    for key in ('state', 'Result', 'balance'):
        for row in rows:
            if row['field'] == key:
                return row['label'] + ' · ' + row['old'] + ' → ' + row['new']
    if len(rows) == 1:
        row = rows[0]
        return row['label'] + ' · ' + row['old'] + ' → ' + row['new']
    return ('%d champs modifiés' % len(rows)) if rows else ''


class Display(object):
    """One cache per view, shared by all visible rows in a request."""
    date = staticmethod(local_date)

    @staticmethod
    def state(value):
        return readable('state', value)

    def __init__(self):
        self.names = {}
        self.targets = {}

    def person(self, actor):
        from bika.lims import api
        from ZODB.POSException import ConflictError
        actor = to_text(actor)
        if not actor:
            return '—'
        if actor not in self.names:
            try:
                user = api.get_user(actor)
                name = user.getProperty('fullname', '') if user is not None else ''
            except ConflictError:
                raise
            except Exception:
                name = ''
            self.names[actor] = to_text(name).strip() or actor
        return self.names[actor]

    def reference(self, item, data, portal):
        from ZODB.POSException import ConflictError
        target = to_text(item['target'])
        kind = item['kind']
        result = dict(ref=target, link='', client='', code='', edition='', title='')
        if kind == 'journal':
            result['ref'] = 'Trace du ' + local_date(data.get('date'))
        elif kind in ('stock', 'supply', 'equipment') and data.get('code'):
            result.update(ref=data['code'], title=data.get('name', ''),
                          link=portal + '/@@trimeta-inventory?' +
                          urlencode(dict(tab='journal', exact=1, search=to_text(data['code']).encode('utf-8'))))
        elif kind == 'audit':
            result.update(title=data.get('title', ''), link=portal + '/@@trimeta-audit?' +
                          urlencode(dict(id=target.encode('utf-8'))))
        elif kind == 'corrective' and data.get('audit_id'):
            result.update(title=data.get('title', ''), link=portal + '/@@trimeta-corrective?' +
                          urlencode(dict(id=target.encode('utf-8'), audit_id=to_text(data['audit_id']).encode('utf-8'))))
        elif UID.match(target):
            if target not in self.targets:
                try:
                    self.targets[target] = resolve(target)
                except ConflictError:
                    raise
                except Exception:
                    # A removed object or a missing field must not hide its trace.
                    self.targets[target] = {}
            path = to_text(data.get('path')).strip('/').split('/')
            if kind in ('Analysis', 'ARReport') and len(path) > 1:
                path.pop()
            result['ref'] = path[-1] or data.get('SampleCode') or 'Référence indisponible'
            result.update(self.targets[target])
        return result


def resolve(uid):
    from AccessControl import getSecurityManager
    from Acquisition import aq_base
    from bika.lims import api
    from ..coa.filename import get_sample_code
    from ..coa.publication import generation_label
    can = getSecurityManager().checkPermission
    obj = api.get_object_by_uid(uid, None)
    if obj is None or not can('View', obj):
        return {}
    kind = api.get_portal_type(obj)
    target = obj
    info = {}
    if kind in ('ARReport', 'Analysis'):
        target = api.get_parent(obj)
        if (target is None or not can('View', target)
                or api.get_portal_type(target) != 'AnalysisRequest'):
            return {}
        if kind == 'ARReport':
            info['edition'] = generation_label(aq_base(obj))
        else:
            info['title'] = to_text(obj.Title())
    info.update(ref=to_text(target.getId()), link=to_text(target.absolute_url()))
    if api.get_portal_type(target) == 'AnalysisRequest':
        info['code'] = to_text(get_sample_code(target))
        client = target.getClient()
        if client is not None and can('View', client):
            info['client'] = to_text(client.Title())
    else:
        info['title'] = to_text(target.Title())
    return info
