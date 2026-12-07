# -*- coding: utf-8 -*-
"""
Telechargement unitaire d'un COA, nomme par le Code echantillon.

Surcharge de `bika.lims.browser.publish.downloadview.DownloadView`,
enregistree sur notre couche (voir interfaces.py). La vue amont est
laissee intacte; on ne redefinit que ce qui change.

Deux differences avec l'amont
-----------------------------
1. Le nom vient du Code echantillon, via `filename.get_report_filename`.

2. L'en-tete `Content-Disposition` entoure le nom de GUILLEMETS.
   L'amont ecrit:

       "inline; filename=%s" % filename

   Cette forme non entouree convenait tant que le nom etait un Sample
   ID (`W-0031`, jamais d'espace). Le Code echantillon, lui, est du
   texte libre: `Vanille Bourbon 2024` y serait tronque au premier
   blanc par la RFC 6266, et le navigateur enregistrerait un fichier
   nomme `Vanille`. `sanitize()` remplace deja les blancs, mais les
   guillemets sont la seconde barriere -- celle qui tient meme si
   `sanitize()` evolue.
"""

import logging

from bika.lims.browser.publish.downloadview import DownloadView
from zExceptions import NotFound

from senaite.trimeta.samplefields.coa import filename as fn
from senaite.trimeta.samplefields.coa.pdf import get_pdf

logger = logging.getLogger("senaite.trimeta.samplefields")


class TrimetaDownloadView(DownloadView):
    """Telechargement d'un COA nomme par le Code echantillon."""

    def __call__(self):
        pdf = get_pdf(self.context)
        if pdf is None:
            raise NotFound("PDF du rapport indisponible")
        return self.download(pdf.data, self.get_report_filename(self.context))

    def get_report_filename(self, report):
        return fn.get_report_filename(report)

    def download(self, data, filename, content_type="application/pdf"):
        """Comme l'amont, mais avec un nom de fichier entre guillemets."""
        response = self.request.response
        response.setHeader(
            "Content-Disposition",
            'inline; filename="{}"'.format(filename))
        response.setHeader("Content-Type", content_type)
        response.setHeader("Content-Length", len(data))
        response.setHeader("Cache-Control", "no-store")
        response.setHeader("Pragma", "no-cache")
        response.write(data)

def readable_report_pdf(report):
    from AccessControl import Unauthorized, getSecurityManager
    from Acquisition import aq_base
    from bika.lims import api
    from senaite.core.permissions import ManageAnalysisRequests
    import hashlib

    manager = getSecurityManager()
    client = api.get_current_client()
    user = manager.getUser()
    external = bool(set(user.getRolesInContext(report)).intersection(
        ("Client", "ClientGuest", "Anonymous")))
    if external or client is not None:
        sample = report.getAnalysisRequest()
        proof = getattr(aq_base(report), "_trimeta_final_evidence", None)
        if (client is None or not proof
                or api.get_uid(sample.getClient()) != api.get_uid(client)
                or not manager.checkPermission("View", sample)
                or not manager.checkPermission("View", report)
                or getattr(aq_base(report), "_trimeta_published_evidence", None)
                   != (api.get_uid(report), api.get_uid(client), proof)
                or tuple(report.getContainedAnalysisRequests()) != (sample,)
                or proof[0][0] != api.get_uid(sample)):
            raise Unauthorized("Report unavailable")
        pdf = get_pdf(report)
        if pdf is None or hashlib.sha256(pdf.data).hexdigest() != proof[1]:
            raise Unauthorized("Report unavailable")
        return pdf
    if not manager.checkPermission(ManageAnalysisRequests, report):
        raise Unauthorized("Report unavailable")
    return get_pdf(report)


class StoredReportDownload(TrimetaDownloadView):

    def __call__(self):
        pdf = readable_report_pdf(self.context)
        if pdf is None:
            raise NotFound("PDF du rapport indisponible")
        return self.download(pdf.data, self.get_report_filename(self.context))
