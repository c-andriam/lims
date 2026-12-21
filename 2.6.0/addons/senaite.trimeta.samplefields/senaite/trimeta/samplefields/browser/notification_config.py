# -*- coding: utf-8 -*-
"""Vue de configuration de simulation reservee aux gestionnaires."""
from __future__ import unicode_literals
import datetime
import transaction
from AccessControl import Unauthorized, getSecurityManager
from BTrees.OOBTree import OOBTree
from persistent.mapping import PersistentMapping
from plone.protect import CheckAuthenticator
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from Products.statusmessages.interfaces import IStatusMessage
from zope.annotation.interfaces import IAnnotations
from senaite.trimeta.samplefields import notification_config, notification_policy
from senaite.trimeta.samplefields.notifications import CATEGORIES
from senaite.trimeta.samplefields.browser.audit import access, number
from senaite.trimeta.samplefields.inventory import Refused, require
from senaite.trimeta.samplefields.compat import to_text

STORE = "senaite.trimeta.notification.config.v1"
DAY_LABELS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")
CATEGORY_LABELS = ("Stock", "Certificats", "Etalonnages", "Audits", "Actions correctives",
                   u"Vérifications métrologiques")
NUMBERS = (("hour", 0, 23), ("minute", 0, 59), ("window_minutes", 1, 60),
           ("horizon", 0, 90), ("max_attempts", 1, 10))


def fresh():
    result = notification_config.fresh()
    result["journal"] = OOBTree()
    return PersistentMapping(result)


def checkbox(form, key):
    value = form.get(key, "")
    require(value in ("", "1"), "Selection invalide.")
    return value == "1"


def parse(form):
    allowed = set(("revision", "reason", "_authenticator", "enabled"))
    allowed.update(key for key, low, high in NUMBERS)
    allowed.update("day_%s" % day for day in range(7))
    allowed.update("cat_"+cat for cat in CATEGORIES)
    require(set(form).issubset(allowed), "Champ non autorise.")
    config = notification_policy.defaults()
    config.update((key, number(form.get(key), low, high)) for key, low, high in NUMBERS)
    config["enabled"] = checkbox(form, "enabled")
    config["weekdays"] = tuple(day for day in range(7) if checkbox(form, "day_%s" % day))
    config["categories"] = tuple(cat for cat in CATEGORIES if checkbox(form, "cat_"+cat))
    return notification_policy.validate(config)


def preview(site, request, config, utc_now):
    """Projection de la prochaine fenetre, a partir des donnees visibles.
    
    Ne lit pas la file du worker isole, ne reserve et ne transmet rien.
    """
    if request.get("REQUEST_METHOD") != "GET" or access(site) != "manage":
        raise Unauthorized("Notification preview denied")
    config = notification_policy.validate(config)
    scheduled = notification_policy.next_slot(config, utc_now)
    if scheduled is None:
        return dict(scheduled="", rows=(), total=0, day="")
    local = scheduled + datetime.timedelta(hours=3)
    from senaite.trimeta.samplefields.browser.reminders import RemindersView, CATEGORY_LABELS, LABELS
    view = RemindersView(site, request)
    view.authorize()
    categories = set(config["categories"])
    rows = []
    if categories.intersection(("stock", "certificate", "calibration", "verification")):
        stock, instruments = view.collect(local.date(), config["horizon"])
        rows.extend(stock)
        rows.extend(instruments)
    if categories.intersection(("audit", "corrective")):
        rows.extend(view.quality(local.date(), config["horizon"]))
    planned = notification_policy.plan(config, scheduled, rows, CATEGORIES)
    display = tuple(dict(row, category_label=CATEGORY_LABELS[row["category"]],
                         state_label=LABELS[row["state_code"]]) for row in planned[:30])
    return dict(scheduled=local.strftime("%Y-%m-%d %H:%M"),
                day=local.date().isoformat(), rows=display, total=len(planned))


class NotificationConfigView(BrowserView):
    template = ViewPageTemplateFile(str("templates/notification_config.pt"))

    def __call__(self):
        from .journal_display import Display
        self.display = Display()
        if access(self.context) != "manage":
            raise Unauthorized("Notification configuration denied")
        request = self.request
        request.response.setHeader("Cache-Control", "private, no-store")
        self.url = to_text(self.context.absolute_url()) + "/@@trimeta-notification-config"
        annotations = IAnnotations(self.context)
        store = annotations.get(STORE)
        if store is None:
            store = fresh()
        method = request.get("REQUEST_METHOD")
        if method == "POST":
            CheckAuthenticator(request)
            point = transaction.savepoint(optimistic=True)
            try:
                form = request.form
                previous = dict(store["config"])
                notification_config.update(
                    store, number(form.get("revision"), 0, 99999999),
                    parse(form), to_text(getSecurityManager().getUser().getId()),
                    datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                    form.get("reason"))
                from .excel_log import record
                record(u'Notifications', u'Configuration', u'Modification', previous,
                       store["config"], form.get("reason", ""), u"SENAITE")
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
                return request.response.redirect(self.url, status=303)
            IStatusMessage(request).addStatusMessage("Configuration de simulation enregistree.", type="info")
            return request.response.redirect(self.url, status=303)
        if method != "GET":
            raise Unauthorized("Unsupported request")
        try:
            self.config = notification_policy.validate(store["config"])
            self.revision = store["revision"]
            self.preview = preview(self.context, request, self.config, datetime.datetime.utcnow())
            self.days = tuple(("day_%s" % i, label, i in self.config["weekdays"])
                              for i, label in enumerate(DAY_LABELS))
            self.categories = tuple(("cat_"+cat, label, cat in self.config["categories"])
                                    for cat, label in zip(CATEGORIES, CATEGORY_LABELS))
            self.numbers = tuple((key, low, high, self.config[key]) for key, low, high in NUMBERS)
            self.page = number(request.form.get("page", "1"), 1, 1000000)
            offset = (self.page-1)*30
            keys = list(reversed(store["journal"].keys()))[offset:offset+30]
            self.history = [store["journal"][key] for key in keys]
            self.pages = max(1, (len(store["journal"])+29)//30)
            self.fields = (("enabled", "Simulation active"), ("hour", "Heure"),
                           ("minute", "Minute"), ("window_minutes", "Fenetre (min)"),
                           ("weekdays", "Jours (0=lundi)"), ("horizon", "Horizon (jours)"),
                           ("max_attempts", "Tentatives maximales"), ("categories", "Categories"))
            return self.template()
        except Refused:
            request.response.setStatus(400)
            return "Invalid configuration request"
