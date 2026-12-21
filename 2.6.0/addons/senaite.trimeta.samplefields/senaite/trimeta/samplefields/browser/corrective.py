# -*- coding: utf-8 -*-
"""Suivi correctif, meme politique d'acces que le registre d'audit."""
from __future__ import unicode_literals
import datetime
import transaction
from AccessControl import Unauthorized, getSecurityManager
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from Products.statusmessages.interfaces import IStatusMessage
from plone.protect import CheckAuthenticator
from zope.annotation.interfaces import IAnnotations
from senaite.trimeta.samplefields import corrective, audit
from senaite.trimeta.samplefields.browser.audit import STORE as AUDIT_STORE, access, fresh, number
from senaite.trimeta.samplefields.inventory import require, Refused
from senaite.trimeta.samplefields.compat import to_text

STORE = "senaite.trimeta.corrective.v1"
LABELS = {"planned": u"Planifi\u00e9e", "in_progress": u"En cours",
          "overdue": u"En retard", "declared_complete": u"R\u00e9alisation d\u00e9clar\u00e9e",
          "effective": u"Efficacit\u00e9 v\u00e9rifi\u00e9e", "ineffective": u"Inefficace"}


def persist(store, audits, operation, parent, identifier, expected, payload, actor, now):
    require(audits is not None and audit.audit_id(parent) in audits["items"], "Audit introuvable.")
    require(expected == store["revision"], "Registre modifie. Actualisez la page.")
    require(not audits["items"][parent].get("closure"), "Audit cloture.")
    require(operation in ("create", "update", "verify"), "Operation invalide.")
    old = store["items"].get(corrective.action_id(identifier)) if operation != "create" else None
    require(old is not None if operation != "create" else not identifier, "Reference invalide.")
    require(not old or old["audit_id"] == parent, "Action hors audit.")
    if operation == "verify":
        new = corrective.verify(old, payload.get("outcome"), payload.get("reason"),
                                actor, now, expected+1)
    else:
        new = corrective.transition(old, parent, payload, actor, now, expected+1)
    # Shared persistent mapping fences concurrent closure and action changes.
    audits["action_epoch"] = audits.get("action_epoch", 0) + 1
    require(store["journal"].insert(new["revision"], audit.event(old, new)), "Conflit journal.")
    store["items"][new["id"]] = new
    store["revision"] = new["revision"]
    return new


class CorrectiveView(BrowserView):
    template = ViewPageTemplateFile(str("templates/corrective.pt"))

    def __call__(self):
        from .journal_display import Display
        self.display = Display()
        role = access(self.context)
        if not role:
            raise Unauthorized("Audit access denied")
        self.manager = role == "manage"
        self.url = to_text(self.context.absolute_url()) + "/@@trimeta-corrective"
        self.audit_url = to_text(self.context.absolute_url()) + "/@@trimeta-audit"
        request = self.request
        request.response.setHeader("Cache-Control", "private, no-store")
        annotations = IAnnotations(self.context)
        audits = annotations.get(AUDIT_STORE)
        store = annotations.get(STORE)
        if store is None:
            store = fresh()
        method = request.get("REQUEST_METHOD")
        if method not in ("GET", "POST"):
            raise Unauthorized("Unsupported request")
        form = request.form
        if method == "POST":
            if not self.manager:
                raise Unauthorized("Audit manager required")
            CheckAuthenticator(request)
            point = transaction.savepoint(optimistic=True)
            try:
                parent = audit.audit_id(form.get("audit_id", ""))
                row = persist(store, audits, form.get("operation"), parent,
                              form.get("id", ""), number(form.get("revision"), 0, 99999999),
                              (dict(outcome=form.get("outcome"), reason=form.get("reason"))
                               if form.get("operation") == "verify" else
                               dict((key, form.get(key, "")) for key in corrective.FIELDS)),
                              to_text(getSecurityManager().getUser().getId()),
                              datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"))
                from .excel_log import record
                change = store["journal"][row["revision"]]
                label = {"create": u"Création", "update": u"Modification", "close": u"Clôture",
                         "verify": u"Vérification"}.get(form.get("operation"), u"Modification")
                record("corrective", row["id"], label, change["before"], change["after"],
                       form.get("reason", ""), u"SENAITE")
                annotations[STORE] = store
            except Exception as exc:
                try:
                    point.rollback()
                except Exception:
                    transaction.doom()
                    raise
                if not isinstance(exc, Refused):
                    raise
                IStatusMessage(request).addStatusMessage(to_text(exc), type="error")
                return request.response.redirect(self.audit_url, status=303)
            return request.response.redirect(self.url+"?audit_id="+parent+"&id="+row["id"], status=303)
        try:
            self.parent = audit.audit_id(form.get("audit_id", ""))
            require(audits is not None and self.parent in audits["items"], "Audit introuvable.")
            self.closed = bool(audits["items"][self.parent].get("closure"))
            self.mode = form.get("mode", "list")
            require(self.mode in ("list", "create", "edit"), "Vue invalide.")
            if self.mode != "list" and (not self.manager or self.closed):
                raise Unauthorized("Audit manager required")
            identifier = form.get("id", "")
            self.item = store["items"].get(corrective.action_id(identifier)) if identifier else None
            require(not identifier or (self.item and self.item["audit_id"] == self.parent), "Action introuvable.")
            require(self.mode != "edit" or self.item, "Action introuvable.")
            require(self.mode != "create" or not identifier, "Reference invalide.")
            self.can_verify = bool(self.manager and not self.closed and self.item
                and self.item["progress"] == 100 and not self.item.get("verification")
                and getSecurityManager().getUser().getId() not in
                (self.item["created_by"], self.item["updated_by"]))
            self.revision = store["revision"]
            self.today = datetime.date.today().isoformat()
            self.window = audit.calendar(form.get("window", self.today), True)
            from senaite.trimeta.samplefields.metrology import date_only
            require(self.window <= "9999-10-01", "Fenetre invalide.")
            self.window_end = (date_only(self.window)+datetime.timedelta(days=89)).isoformat()
            self.page = number(form.get("page", "1"), 1, 1000000)
            offset = (self.page-1)*30
            self.rows, self.history = [], []
            if self.item:
                keys = [key for key in reversed(store["journal"].keys())
                        if store["journal"][key]["id"] == identifier]
                self.total = len(keys)
                self.history = [store["journal"][key] for key in keys[offset:offset+30]]
            else:
                rows = [row for row in store["items"].values() if row["audit_id"] == self.parent and not row.get("archived")]
                rows.sort(key=lambda row: (row["start"], row["id"]))
                self.total = len(rows)
                for row in rows[offset:offset+30]:
                    bar = corrective.gantt(row, self.window)
                    style = "height:20px;margin-left:%.6f%%;width:%.6f%%" % (bar["left"], bar["width"]) if bar else ""
                    self.rows.append(dict(row, state=LABELS[corrective.status(row, self.today)],
                                          bar=bar, bar_style=style))
            self.pages = max(1, (self.total+29)//30)
            self.fields = (("title", "Action", "text"), ("responsible", "Responsable", "text"),
                           ("start", "Debut", "date"), ("due", "Echeance", "date"),
                           ("progress", "Avancement (%)", "number"), ("evidence", "Justification", "textarea"))
            return self.template()
        except Refused:
            request.response.setStatus(400)
            return "Invalid corrective request"
