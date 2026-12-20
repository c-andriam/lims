# -*- coding: utf-8 -*-
"""Saisie native des repetitions d'une analyse avant verification."""
import hashlib
import json
import logging

from AccessControl import Unauthorized
from bika.lims import api
from bika.lims.api.security import check_permission
from plone.protect import CheckAuthenticator
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from zope.event import notify
from zope.lifecycleevent import ObjectModifiedEvent
from senaite.core.permissions import EditFieldResults, EditResults
from senaite.core.permissions import FieldEditAnalysisResult

from senaite.trimeta.samplefields.defaults import build_interims
from senaite.trimeta.samplefields.defaults import setup_dynamic_calculation
from senaite.trimeta.samplefields.repetitions import KEYWORD
from senaite.trimeta.samplefields.repetitions import is_repetition_calculation
from senaite.trimeta.samplefields.repetitions import normalize_values

from senaite.trimeta.samplefields.security.revision import (
    apply_scientific_mutation,
)
from senaite.trimeta.samplefields.security.snapshot import (
    collect_calculation,
)

logger = logging.getLogger("senaite.trimeta.samplefields")


def can_edit(analysis, request):
    """Permissions natives et verrouillage explicite apres soumission."""
    if getattr(analysis, "portal_type", None) != "Analysis":
        return False
    sample = analysis.getRequest()
    if sample is None or api.get_workflow_status_of(analysis) not in (
            "unassigned", "assigned"):
        return False
    if not is_repetition_calculation(analysis.getCalculation()):
        return False
    permission = EditFieldResults if analysis.getPointOfCapture() == "field" else EditResults
    return (api.is_active(sample) and check_permission(permission, analysis)
            and check_permission(FieldEditAnalysisResult, analysis))


def revision(analysis):
    """Refuse l'ecrasement d'une saisie modifiee dans un autre onglet."""
    calculation = analysis.getCalculation()
    values = [analysis.getInterimFields(), analysis.getResult(),
              api.get_uid(calculation), api.get_workflow_status_of(analysis)]
    payload = json.dumps(values, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class RepetitionsView(BrowserView):
    index = ViewPageTemplateFile("templates/repetitions.pt")

    def __call__(self):
        if not can_edit(self.context, self.request):
            raise Unauthorized(u"Cette analyse ne permet pas la saisie de repetitions.")
        self.error = u""
        self.saved = False
        self.token = revision(self.context)
        self.values = [field.get("value", "")
                       for field in self.context.getInterimFields()
                       if KEYWORD.match(field.get("keyword", ""))]
        if not self.values:
            self.values = ["", ""]
        if self.request.get("REQUEST_METHOD") == "POST":
            CheckAuthenticator(self.request)
            values = self.request.form.get("repetitions", [])
            self.values = values if isinstance(values, list) else [values]
            try:
                self.save()
                self.saved = True
            except ValueError as error:
                self.error = str(error)
                self.token = self.request.form.get("revision", "")
            except Exception:
                self.error = u"Enregistrement impossible. Aucune valeur n'a ete modifiee."
                self.token = self.request.form.get("revision", "")
        if self.saved:
            self.token = revision(self.context)
        return self.index()

    def save(self):
        """Save repetitions and scientific evidence atomically."""

        if not can_edit(self.context, self.request):
            raise Unauthorized(
                u"Cette analyse ne permet pas la saisie de repetitions."
            )

        values = normalize_values(self.values)

        sample = self.context.getRequest()

        def mutate():

            if not can_edit(self.context, self.request):
                raise Unauthorized(
                    u"La modification de cette analyse est interdite."
                )

            if self.request.form.get("revision") != revision(
                self.context
            ):
                raise ValueError(
                    u"L'analyse a change. "
                    u"Rechargez la page avant de saisir a nouveau."
                )

            calculation_before = collect_calculation(
                self.context.getCalculation()
            )

            calculation = setup_dynamic_calculation(
                api.get_portal()
            )

            if calculation is None:
                raise ValueError(
                    u"Le calcul de moyenne est indisponible."
                )

            if collect_calculation(calculation) != calculation_before:
                raise ValueError(
                    u"La configuration du calcul partage a change. "
                    u"Une qualification scientifique est necessaire."
                )

            fields = build_interims(len(values))

            for field, value in zip(fields, values):
                field["value"] = value

            others = [
                dict(field)
                for field in self.context.getInterimFields()
                if not KEYWORD.match(field.get("keyword", ""))
            ]

            previous = {f["keyword"]: f.get("value", "") for f in self.context.getInterimFields()
                        if KEYWORD.match(f.get("keyword", ""))}
            self.context.setCalculation(calculation)
            self.context.setInterimFields(others + fields)
            self.context.setDetectionLimitOperand("")

            success = self.context.calculateResult(override=True)

            if success is False:
                raise ValueError(
                    u"Le calcul scientifique a echoue."
                )

            self.context.reindexObject()

            notify(ObjectModifiedEvent(self.context))
            from .excel_log import record
            record("repetitions", api.get_uid(self.context), u"Modification", previous,
                   {f["keyword"]: f.get("value", "") for f in fields}, source=u"SENAITE")

            if collect_calculation(
                self.context.getCalculation()
            ) != calculation_before:
                raise ValueError(
                    u"Le calcul partage a ete modifie."
                )

        try:
            apply_scientific_mutation(sample, mutate)

        except Exception:
            logger.exception(
                "Enregistrement scientifique des repetitions annule"
            )
            raise

        self.values = values

    def formatted_mean(self):
        from senaite.trimeta.samplefields.result_precision import format_measure, request_decimal_mark
        mark = request_decimal_mark(self.request, api.get_setup().getResultsDecimalMark())
        return format_measure(self.context.getResult(), mark)

    def back_url(self):
        return self.context.getRequest().absolute_url()
