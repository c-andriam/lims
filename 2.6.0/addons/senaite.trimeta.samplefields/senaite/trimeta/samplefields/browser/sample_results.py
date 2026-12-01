# -*- coding: utf-8 -*-
"""Precision d'affichage dans les trois tableaux de la fiche echantillon.

Les vues natives restent responsables des droits, de la saisie, des etats,
des calculs et des indicateurs de conformite. Seul formatted_result est
remplace apres le traitement natif, avec le meme formateur que les WS.
"""
import logging

from bika.lims.browser.analysisrequest.tables import LabAnalysesTable
from bika.lims.browser.analysisrequest.tables import FieldAnalysesTable
from bika.lims.browser.analysisrequest.tables import QCAnalysesTable
from senaite.trimeta.samplefields.worksheet.export import worksheet_result, present_calculated_result

logger = logging.getLogger("senaite.trimeta.samplefields")


class SampleResultPrecisionMixin(object):
    """Ne touche jamais a Result, aux donnees ni aux droits natifs."""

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
                analysis, item["formatted_result"], self.dmk)
        except Exception:
            # Un format inattendu ne doit pas bloquer la fiche ni effacer
            # la valeur native. Les details restent dans le journal serveur.
            logger.exception("Precision du resultat de la fiche indisponible")


class TrimetaLabAnalysesTable(SampleResultPrecisionMixin, LabAnalysesTable):
    """Analyses de laboratoire."""


class TrimetaFieldAnalysesTable(SampleResultPrecisionMixin, FieldAnalysesTable):
    """Analyses de terrain."""


class TrimetaQCAnalysesTable(SampleResultPrecisionMixin, QCAnalysesTable):
    """Analyses de controle qualite; restent en lecture seule."""
