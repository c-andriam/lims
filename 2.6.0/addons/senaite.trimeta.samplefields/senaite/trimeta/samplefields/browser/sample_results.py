# -*- coding: utf-8 -*-
"""Precision d'affichage dans les trois tableaux de la fiche echantillon.

Les vues natives restent responsables des droits, de la saisie, des etats,
des calculs et des indicateurs de conformite. Seul formatted_result est
remplace apres le traitement natif, avec le meme formateur que les WS.
"""
import logging
from senaite.trimeta.samplefields.result_precision import MeasurePresentationMixin

from bika.lims.browser.analysisrequest.tables import LabAnalysesTable
from bika.lims.browser.analysisrequest.tables import FieldAnalysesTable
from bika.lims.browser.analysisrequest.tables import QCAnalysesTable
from senaite.trimeta.samplefields.worksheet.export import worksheet_result, present_calculated_result

logger = logging.getLogger("senaite.trimeta.samplefields")


from senaite.trimeta.samplefields.security.http import ScientificListingMixin


class SampleResultPrecisionMixin(MeasurePresentationMixin):
    """Ne touche jamais a Result ni aux donnees persistantes."""

    def folderitem(self, obj, item, index):
        item = super(SampleResultPrecisionMixin, self).folderitem(obj, item, index)
        return present_calculated_result(item)

    def _folder_item_result(self, analysis_brain, item):
        super(SampleResultPrecisionMixin, self)._folder_item_result(
            analysis_brain, item)

        # SENAITE ne fournit formatted_result que pour un resultat present
        # et accessible (permission ViewResults). Ne jamais le creer ici.
        if "formatted_result" not in item or item.get("Result") in (None, ""):
            return

        try:
            analysis = self.get_object(analysis_brain)
            item["formatted_result"] = worksheet_result(
                analysis, item["formatted_result"], self.presentation_decimal_mark())
        except Exception:
            # Un format inattendu ne doit pas bloquer la fiche ni effacer
            # la valeur native. Les details restent dans le journal serveur.
            logger.exception("Precision du resultat de la fiche indisponible")


class RepetitionAutosaveListingMixin(object):
    """Expose autosave metadata without changing native row values."""

    def folderitem(self, obj, item, index):
        item = super(
            RepetitionAutosaveListingMixin, self
        ).folderitem(obj, item, index)

        if item.get("portal_type") != "Analysis":
            return item

        if not item.get("interimfields"):
            return item

        from plone.protect.authenticator import createToken
        from senaite.trimeta.samplefields.browser.repetition_autosave import (
            autosave_revision,
            can_autosave,
            values_of,
        )

        analysis = self.get_object(obj)

        if not can_autosave(analysis, self.request):
            return item

        values = values_of(analysis)

        if not set(values).issubset(item.get("allow_edit", [])):
            return item

        item["trimeta_autosave"] = {
            "url": analysis.absolute_url() + "/trimeta-repetition-autosave",
            "revision": autosave_revision(analysis),
            "csrf": createToken(),
            "values": values,
        }

        return item


class TrimetaLabAnalysesTable(ScientificListingMixin, RepetitionAutosaveListingMixin, SampleResultPrecisionMixin, LabAnalysesTable):
    """Analyses de laboratoire."""

    scientific_capture_point = "lab"


class TrimetaFieldAnalysesTable(ScientificListingMixin, RepetitionAutosaveListingMixin, SampleResultPrecisionMixin, FieldAnalysesTable):
    """Analyses de terrain."""

    scientific_capture_point = "field"


class TrimetaQCAnalysesTable(ScientificListingMixin, SampleResultPrecisionMixin, QCAnalysesTable):
    """Analyses de controle qualite; restent en lecture seule."""

    scientific_readonly = True
