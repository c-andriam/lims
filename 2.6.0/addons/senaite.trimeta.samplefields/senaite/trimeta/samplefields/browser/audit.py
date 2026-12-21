# -*- coding: utf-8 -*-
"""Registre d'audit local au site, ecritures atomiques et controlees."""
from __future__ import unicode_literals
import datetime
import re
import transaction
from AccessControl import Unauthorized, getSecurityManager
from BTrees.OOBTree import OOBTree
from persistent.mapping import PersistentMapping
from plone.protect import CheckAuthenticator
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from Products.statusmessages.interfaces import IStatusMessage
from zope.annotation.interfaces import IAnnotations
from senaite.trimeta.samplefields import audit
from senaite.trimeta.samplefields.inventory import Refused, require
from senaite.trimeta.samplefields.compat import string_types, to_text

STORE = "senaite.trimeta.audit.v1"


def access(site):
    user = getSecurityManager().getUser()
    return audit.access(user.getRolesInContext(site), user.getId())


def fresh():
    return PersistentMapping(dict(revision=0, items=OOBTree(), journal=OOBTree()))


def persist(store, operation, identifier, expected, payload, actor, now):
    """Appel interne uniquement; le navigateur impose les droits et le CSRF."""
    require(expected == store["revision"], "Registre modifie. Actualisez la page.")
    require(operation in ("create", "update"), "Operation invalide.")
    old = None
    if operation == "update":
        old = store["items"].get(audit.audit_id(identifier))
        require(old is not None, "Audit introuvable.")
    else:
        require(not identifier, "Reference imposee interdite.")
    new = audit.transition(old, payload, actor, now, expected + 1)
    entry = audit.event(old, new)
    require(store["journal"].insert(new["revision"], entry), "Conflit journal.")
    store["items"][new["id"]] = new
    store["revision"] = new["revision"]
    return new


def close_audit(store, actions, identifier, expected, action_expected, reason, actor, now):
    require(store["revision"] == expected, "Registre modifie. Actualisez la page.")
    require((actions["revision"] if actions is not None else 0) == action_expected,
            "Actions modifiees. Actualisez la page.")
    old = store["items"].get(audit.audit_id(identifier))
    require(expected < 99999999, "Revision hors limites.")
    new = audit.close(old, actions["items"].values() if actions is not None else (),
                      reason, actor, now, expected+1)
    # Both closure and corrective changes write the same fence.
    store["action_epoch"] = store.get("action_epoch", 0) + 1
    require(store["journal"].insert(new["revision"], audit.event(old, new)), "Conflit journal.")
    store["items"][new["id"]] = new
    store["revision"] = new["revision"]
    return new


def number(value, minimum, maximum):
    require(isinstance(value, string_types) and re.match(r"^[0-9]{1,8}\Z", value),
            "Parametre numerique invalide.")
    result = int(value)
    require(minimum <= result <= maximum, "Parametre hors limites.")
    return result


class AuditView(BrowserView):
    template = ViewPageTemplateFile(str("templates/audit.pt"))

    def __call__(self):
        from .journal_display import Display
        self.display = Display()
        role = access(self.context)
        if not role:
            raise Unauthorized("Audit access denied")
        self.manager = role == "manage"
        self.url = to_text(self.context.absolute_url()) + "/@@trimeta-audit"
        request = self.request
        request.response.setHeader("Cache-Control", "private, no-store")
        store = IAnnotations(self.context).get(STORE)
        if store is None:
            store = fresh()
        method = request.get("REQUEST_METHOD")
        if method == "POST":
            if not self.manager:
                raise Unauthorized("Audit manager required")
            CheckAuthenticator(request)
            point = transaction.savepoint(optimistic=True)
            try:
                form = request.form
                payload = dict((key, form.get(key, "")) for key in audit.FIELDS)
                actor = to_text(getSecurityManager().getUser().getId())
                now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
                expected = number(form.get("revision"), 0, 99999999)
                if form.get("operation") == "close":
                    from senaite.trimeta.samplefields.browser.corrective import STORE as ACTION_STORE
                    actions = IAnnotations(self.context).get(ACTION_STORE)
                    row = close_audit(store, actions, form.get("id", ""), expected,
                                      number(form.get("action_revision"), 0, 99999999),
                                      form.get("reason"), actor, now)
                else:
                    row = persist(store, form.get("operation"), form.get("id", ""),
                                  expected, payload, actor, now)
                from .excel_log import record
                change = store["journal"][row["revision"]]
                label = {"create": u"Création", "update": u"Modification", "close": u"Clôture",
                         "verify": u"Vérification"}.get(form.get("operation"), u"Modification")
                record("audit", row["id"], label, change["before"], change["after"],
                       form.get("reason", ""), u"SENAITE")
                IAnnotations(self.context)[STORE] = store
            except Exception as exc:
                try:
                    point.rollback()
                except Exception:
                    transaction.doom()
                    raise
                if not isinstance(exc, Refused):
                    raise
                IStatusMessage(request).addStatusMessage(to_text(exc), type="error")
                return request.response.redirect(self.url, status=303)
            IStatusMessage(request).addStatusMessage("Audit enregistre.", type="info")
            return request.response.redirect(self.url + "?id=" + row["id"], status=303)
        if method != "GET":
            raise Unauthorized("Unsupported request")
        try:
            self.revision = store["revision"]
            self.mode = request.form.get("mode", "list")
            identifier = request.form.get("id", "")
            require(self.mode in ("list", "create", "edit"), "Vue invalide.")
            if self.mode != "list" and not self.manager:
                raise Unauthorized("Audit manager required")
            require(self.mode != "create" or not identifier, "Reference invalide.")
            self.item = store["items"].get(audit.audit_id(identifier)) if identifier else None
            require(not identifier or self.item is not None, "Audit introuvable.")
            require(self.mode != "edit" or self.item is not None, "Audit introuvable.")
            require(self.mode != "edit" or not self.item.get("closure"), "Audit cloture.")
            from senaite.trimeta.samplefields.browser.corrective import STORE as ACTION_STORE
            actions = IAnnotations(self.context).get(ACTION_STORE)
            self.action_revision = actions["revision"] if actions is not None else 0
            self.page = number(request.form.get("page", "1"), 1, 1000000)
            offset = (self.page - 1) * 30
            self.rows = []
            self.history = []
            if self.item:
                keys = [key for key in reversed(store["journal"].keys())
                        if store["journal"][key]["id"] == identifier]
                self.total = len(keys)
                self.history = [store["journal"][key] for key in keys[offset:offset+30]]
            else:
                active = [k for k in reversed(store["items"].keys()) if not store["items"][k].get("archived")]
                self.total = len(active)
                keys = active[offset:offset+30]
                self.rows = [store["items"][key] for key in keys]
            self.pages = max(1, (self.total + 29) // 30)
            self.fields = (("date", "Date audit", "date"), ("auditor", "Auditeur", "text"),
                           ("audited", "Audite", "text"), ("observation", "Observations", "textarea"),
                           ("finding", "Ecarts", "textarea"), ("recommendation", "Recommandations", "textarea"),
                           ("next_date", "Prochain audit", "date"))
            return self.template()
        except Refused:
            request.response.setStatus(400)
            return "Invalid audit request"
