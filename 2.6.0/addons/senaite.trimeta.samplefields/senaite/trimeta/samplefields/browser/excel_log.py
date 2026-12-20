# -*- coding: utf-8 -*-
"""Portal-scoped append-only events. Withdrawals retain the original event."""
import datetime
import json
import uuid
from xml.sax.saxutils import escape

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
    return 'Manager' in getSecurityManager().getUser().getRolesInContext(api.get_portal())


def record(kind, target, action, before, after, reason=u''):
    annotations = IAnnotations(api.get_portal())
    if LOG not in annotations:
        annotations[LOG] = OOBTree()
    stamp = datetime.datetime.utcnow().isoformat()
    key = stamp + '-' + uuid.uuid4().hex
    actor = to_text(getSecurityManager().getUser().getId())
    def dump(value):
        return json.dumps(value, ensure_ascii=False, default=to_text, sort_keys=True)
    annotations[LOG][key] = dict(actor=actor, date=stamp, kind=kind, target=to_text(target),
                                 action=action, before=dump(before), after=dump(after),
                                 reason=reason)
    return key


def withdraw(key, reason):
    if not admin():
        raise Unauthorized()
    annotations = IAnnotations(api.get_portal())
    item = annotations.get(LOG, {}).get(key)
    reason = to_text(reason).strip()
    if not item or item['kind'] == 'journal' or not 1 <= len(reason) <= 512:
        raise ValueError()
    if REMOVED not in annotations:
        annotations[REMOVED] = OOBTree()
    removed = annotations[REMOVED]
    if not removed.insert(key, True):
        raise ValueError()
    record('journal', key, u'Retrait du journal', dict(actor=item['actor'], target=item['target'],
           kind=item['kind'], date=item['date']), {}, reason)


class Journal(BrowserView):
    def __call__(self):
        if not admin():
            raise Unauthorized()
        req = self.request
        res = req.response
        res.setHeader('Cache-Control', 'private, no-store')
        res.setHeader('Content-Type', 'text/html; charset=utf-8')
        res.setHeader('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'self'")
        if req.get('REQUEST_METHOD') == 'POST':
            CheckAuthenticator(req)
            try:
                withdraw(str(req.form.get('entry', '')), req.form.get('reason', ''))
            except ValueError:
                res.setStatus(400)
                return u'Entrée indisponible ou motif invalide.'.encode('utf-8')
            return res.redirect(self.context.absolute_url() + '/@@trimeta-excel-log', status=303)
        if req.get('REQUEST_METHOD') != 'GET':
            raise Unauthorized()
        annotations = IAnnotations(api.get_portal())
        log = annotations.get(LOG, OOBTree())
        removed = annotations.get(REMOVED, {})
        show = req.form.get('archives') == '1'
        token = createToken()
        cursor = req.form.get('before', '')
        entries = log.keys(max=str(cursor), excludemax=True) if cursor else log.keys()
        body = [u"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Journal Excel</title>
        <style>body{font:15px sans-serif;color:#203436;margin:3%}table{border-collapse:collapse;width:100%}
        td,th{text-align:left;border-bottom:1px solid #ddd;padding:.65rem;vertical-align:top}
        pre{max-width:40rem;white-space:pre-wrap;overflow-wrap:anywhere}a{color:#17617a}</style>
        <a href="./">Accueil</a> · <a href="?archives=0">Journal</a> · <a href="?archives=1">Avec archives</a>
        <h1>Journal des imports Excel</h1><table><tr><th>Date UTC / auteur</th><th>Objet</th>
        <th>Opération</th><th>Valeurs</th><th>Retrait</th></tr>"""]
        n = 0
        for key in reversed(entries):
            if not show and key in removed:
                continue
            if n == 50:
                body.append(u'<tr><td><a href="?archives=%d&amp;before=%s">Suite</a></td></tr>' % (show, last))
                break
            last = key
            n += 1
            item = {k: escape(to_text(v)) for k, v in log[key].items()}
            item['form'] = u'Archivé' if key in removed else u''
            if key not in removed and item['kind'] != 'journal':
                item['form'] = u"""<details><summary>Retirer</summary><form method="post">
                <input type="hidden" name="_authenticator" value="%s"><input type="hidden" name="entry" value="%s">
                <input required maxlength="512" name="reason" placeholder="Motif obligatoire">
                <button>Confirmer le retrait</button></form></details>""" % (token, key)
            body.append(u"""<tr><td>%(date)s<br>%(actor)s</td><td>%(kind)s<br>%(target)s</td>
            <td>%(action)s<br>%(reason)s</td><td><details><summary>Avant / après</summary>
            <pre>%(before)s</pre><pre>%(after)s</pre></details></td><td>%(form)s</td></tr>""" % item)
        return (u''.join(body) + u'</table></html>').encode('utf-8')
