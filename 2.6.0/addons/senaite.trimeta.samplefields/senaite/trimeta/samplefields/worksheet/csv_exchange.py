# -*- coding: utf-8 -*-
"""Round-trip a worksheet template bound to its operator and revisions."""
import csv
import hashlib
import io
import json
from decimal import Decimal, InvalidOperation

import transaction
from AccessControl import Unauthorized, getSecurityManager
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from Products.statusmessages.interfaces import IStatusMessage
from bika.lims import api
from plone.app.layout.viewlets.common import ViewletBase
from plone.protect import createToken
from plone.protect.authenticator import AuthenticatorView
from senaite.core.permissions import EditFieldResults, EditResults, ViewResults
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses
from zope.component import getMultiAdapter

from senaite.trimeta.samplefields.compat import to_text
from senaite.trimeta.samplefields.indexers import get_field_value
from senaite.trimeta.samplefields.security.ajax import apply_ajax_save_queue
from senaite.trimeta.samplefields.security.resolver import protect_read
from senaite.trimeta.samplefields.security.revision import capture_revision
from senaite.trimeta.samplefields.security.snapshot import object_uid
from senaite.trimeta.samplefields.security.submit import TrimetaSubmitAdapter
from .csv_preview import MAX_BYTES, PY2, PreviewError, _rows, preview_numeric_results

COLUMNS = ("Feuille", "Echantillon", "Code", "Analyse", "Unite",
           "Actuel", "Resultat", "Identifiant", "Revision", "Modele")


def _cell(value):
    text = to_text(value)
    if text.lstrip().startswith(("=", "+", "-", "@")):
        return u"'" + text
    return text


def render_csv(rows):
    stream = io.BytesIO() if PY2 else io.StringIO(newline="")
    writer = csv.writer(stream, delimiter=";", quoting=csv.QUOTE_ALL)
    for row in rows:
        writer.writerow([to_text(v).encode("utf-8") for v in row] if PY2 else row)
    data = stream.getvalue()
    data = b"\xef\xbb\xbf" + (data if PY2 else data.encode("utf-8"))
    if len(data) > MAX_BYTES:
        raise PreviewError("too_large")
    return data


def internal(context):
    roles = set(getSecurityManager().getUser().getRolesInContext(context))
    return ('Authenticated' in roles and not roles.intersection(
        {'Anonymous', 'Client', 'ClientGuest', 'RegulatoryInspector'}))


class ExchangeControls(ViewletBase):
    index = ViewPageTemplateFile("templates/csv_exchange.pt")

    def render(self):
        if not internal(self.context) or not getSecurityManager().checkPermission(
                EditResults, self.context):
            return ""
        return self.index()


class WorksheetCSV(BrowserView):

    point = None
    states = ("assigned",)
    listing_name = "analyses_classic_view"
    destination = "/manage_results"

    def analyses(self):
        return self.context.getAnalyses()

    def _projection(self):
        manager = getSecurityManager()
        actor = manager.getUser().getId()
        checker = TrimetaSubmitAdapter(self.context, self.request)
        protect_read(self.context)
        snapshots = {}
        rows = []
        for item in self.analyses():
            if (item.portal_type != "Analysis" or
                    api.get_workflow_status_of(item) not in self.states or
                    not manager.checkPermission("View", item) or
                    not manager.checkPermission(ViewResults, item) or
                    item.getAnalyst() != actor or
                    item.getResultType() != "numeric" or
                    item.getCalculation() is not None or
                    item.getResultOptions() or item.getDetectionLimitOperand()):
                continue
            sample = checker._check_analysis(item)
            if not internal(sample) or not internal(item):
                raise Unauthorized("External role")
            checker._check_field(item, "Result")
            if not item.getField("Result").checkPermission("set", item):
                raise Unauthorized("Result field unavailable")
            uid = object_uid(sample)
            if uid not in snapshots:
                snapshots[uid] = capture_revision(sample)[-1]["snapshot"]
            rows.append(tuple(_cell(v) for v in (
                api.get_id(self.context), api.get_id(sample),
                get_field_value(sample, "SampleCode"), item.getKeyword(),
                item.getUnit(), item.getResult(), "",
                "A-" + object_uid(item), "V-" + str(snapshots[uid][1]))))
        if not rows:
            raise PreviewError("no_editable_rows")
        rows.sort(key=lambda row: row[7])
        states = [(row[7], api.get_workflow_status_of(api.get_object_by_uid(str(row[7][2:]))))
                  for row in rows]
        payload = json.dumps([object_uid(self.context), self.point, states, snapshots, rows],
                             sort_keys=True, ensure_ascii=True)
        extra = "trimeta-worksheet-v1:" + hashlib.sha256(payload.encode("ascii")).hexdigest()
        return rows, extra

    def _exchange(self, listing, action):
        rows, extra = self._projection()
        if action == "export":
            stamp = "T1-" + createToken(extra=extra)
            return render_csv([COLUMNS] + [row + (stamp,) for row in rows])
        upload = self.request.form.get("worksheet_file")
        if not hasattr(upload, "read"):
            raise PreviewError("missing_file")
        data = upload.read(MAX_BYTES + 1)
        records = _rows(data, ";")
        if next(records, (0, ()))[1] != COLUMNS:
            raise PreviewError("header_mismatch", 1)
        first = next(records, (0, ()))[1]
        if len(first) != len(COLUMNS) or not first[-1].startswith("T1-"):
            raise PreviewError("invalid_template")
        stamp = first[-1]
        # Domain-specific Plone token distinct from the POST authenticator.
        proof = AuthenticatorView(self.context, {"_authenticator": str(stamp[3:])})
        if not proof.verify(extra=extra):
            raise PreviewError("stale_template")
        batch = preview_numeric_results(
            data, COLUMNS, [row + (stamp,) for row in rows],
            "Identifiant", "Resultat", ";", "both")
        queue = {str(key[2:]): {"Result": str(value)} for key, value in batch}
        if not queue:
            return 0
        previous = {uid: api.get_workflow_status_of(api.get_object_by_uid(uid))
                    for uid in queue}
        listing._check_capture_scope(queue)
        apply_ajax_save_queue(listing, queue)
        for uid, fields in queue.items():
            analysis = api.get_object_by_uid(uid)
            stored = analysis.getField("Result").get(analysis)
            if (api.get_workflow_status_of(analysis) != previous[uid] or
                    Decimal(to_text(stored).replace(",", ".")) != Decimal(fields["Result"])):
                raise ValueError("Unexpected stored measurement")
        return len(queue)

    def __call__(self):
        listing = getMultiAdapter((self.context, self.request),
                                  name=self.listing_name)
        listing._check_scientific_request()
        if not internal(self.context):
            raise Unauthorized("Internal staff only")
        action = self.request.form.get("csv_action")
        if action not in ("export", "import"):
            raise Unauthorized("Invalid CSV operation")
        response = self.request.response
        response.setHeader("Cache-Control", "no-store")
        checkpoint = transaction.savepoint(optimistic=True)
        try:
            excel = self.request.form.get("format_bulk") == "xlsx"
            if excel:
                from .analysis_book import exchange_book
                result = exchange_book(self, listing, action)
            else:
                result = self._exchange(listing, action)
            if excel and action == "export":
                response.setHeader("Content-Type",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                response.setHeader("Content-Disposition",
                                   'attachment; filename="Trimeta-analyses.xlsx"')
                return result
            if action == "export":
                response.setHeader("Content-Type", "text/csv; charset=utf-8")
                response.setHeader("Content-Disposition",
                                   'attachment; filename="Trimeta-resultats.csv"')
                return result
            message = u"%d analyse(s) mise(s) à jour, sans soumission." % result
            level = "info"
        except Exception as exc:
            try:
                checkpoint.rollback()
            except Exception:
                transaction.doom()
                raise
            if not isinstance(exc, (ValueError, InvalidOperation)):
                raise
            message = u"Fichier refusé. Aucune écriture. Réexportez le modèle à jour."
            if isinstance(exc, PreviewError):
                if exc.reason == "no_editable_rows":
                    message = u"Aucune analyse numérique modifiable à votre nom."
                elif exc.line:
                    message += u" Ligne %d." % exc.line
            level = "error"
        IStatusMessage(self.request).addStatusMessage(message, type=level)
        return response.redirect(self.context.absolute_url() + self.destination, status=303)


class LabCSV(WorksheetCSV):
    point = "lab"
    states = ("assigned", "unassigned")
    listing_name = "table_lab_analyses"
    destination = ""

    def analyses(self):
        return [a for a in resolve_sample_analyses(self.context)
                if a.getPointOfCapture() == self.point]


class FieldCSV(LabCSV):
    point = "field"
    states = ("assigned", "unassigned", "registered")
    listing_name = "table_field_analyses"


class SampleControls(ExchangeControls):
    def render(self):
        manager = getSecurityManager()
        if not internal(self.context):
            return ""
        scopes = []
        for point, permission, title in (
                ("lab", EditResults, u"Laboratoire / Lab"),
                ("field", EditFieldResults, u"Terrain / Field")):
            if manager.checkPermission(permission, self.context):
                scopes.append((point, title))
        return self.index(scopes=scopes) if scopes else ""
