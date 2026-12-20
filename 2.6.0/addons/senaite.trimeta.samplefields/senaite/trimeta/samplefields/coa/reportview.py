# -*- coding: utf-8 -*-
"""
Logo du laboratoire sur TOUS les rapports, quel que soit le gabarit.

senaite.impress ecrit le logo SENAITE en dur dans son en-tete
(analysisrequest/templates/header.pt) et ne propose aucun reglage. Le
remplacer dans notre seul gabarit COA ne suffisait pas: un utilisateur
qui choisit un gabarit de SENAITE dans l'ecran de publication
retrouvait le logo SENAITE dans le PDF.

Point d'extension officiel
--------------------------
`PublishView.get_report_view_controller` cherche d'abord un adaptateur
qui adapte AUSSI le contexte::

    queryMultiAdapter((context, model_or_collection, request),
                      interface, name="AnalysisRequest")

et ne retombe sur celui de senaite.impress qu'a defaut -- le commentaire
du code dit explicitement que c'est la pour permettre a un tiers de
redefinir la vue via une couche navigateur. On enregistre donc nos vues
sur ISenaiteTrimetaLayer, et l'en-tete de tous les gabarits passe par
notre HEADER_TEMPLATE.

Nos vues recoivent TROIS arguments la ou celles de senaite.impress en
recoivent deux: le contexte s'ajoute devant. `self.context` reste ce
qu'en fait la classe de base (le portail), dont dependent les gabarits.
"""

import logging
from DateTime import DateTime
from xml.sax.saxutils import escape
from bika.lims import api
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from senaite.impress.analysisrequest.reportview import MultiReportView
from senaite.impress.analysisrequest.reportview import SingleReportView
from senaite.impress.interfaces import IMultiReportView
from senaite.impress.interfaces import IReportView
from zope.interface import implementer
from zope.i18n.interfaces import IUserPreferredLanguages
from senaite.trimeta.samplefields.coa.language import coa_term, coa_decimal_mark
from senaite.trimeta.samplefields.datetime_policy import format_lab_datetime
from zope.i18nmessageid import MessageFactory
from senaite.trimeta.samplefields.coa.validation import validation_details
from senaite.trimeta.samplefields.coa.publication import publication_details, public_person_name
from senaite.trimeta.samplefields.coa.precision import format_coa_number
from senaite.trimeta.samplefields.coa.laboratory import (
    laboratory_identity, laboratory_number, footer_lines, reproduction_notice)
from senaite.trimeta.samplefields.compat import to_text
from senaite.trimeta.samplefields.worksheet.export import worksheet_result

HEADER_TEMPLATE = ViewPageTemplateFile("templates/header.pt")
COA_RESULTS_TEMPLATE = ViewPageTemplateFile("templates/results.pt")
COA_BODY_TEMPLATE = ViewPageTemplateFile("templates/coa_body.pt")
COA_HEADER_TEMPLATE = ViewPageTemplateFile("templates/coa_header.pt")
COA_INFO_TEMPLATE = ViewPageTemplateFile("templates/coa_info.pt")
COA_FOOTER_TEMPLATE = ViewPageTemplateFile("templates/coa_footer.pt")
COA_DISCREETER_TEMPLATE = ViewPageTemplateFile("templates/coa_discreeter.pt")
COA_ALERTS_TEMPLATE = ViewPageTemplateFile("templates/coa_alerts.pt")
COA_INTERPRETATIONS_TEMPLATE = ViewPageTemplateFile("templates/coa_interpretations.pt")
COA_REMARKS_TEMPLATE = ViewPageTemplateFile("templates/coa_remarks.pt")
COA_ATTACHMENTS_TEMPLATE = ViewPageTemplateFile("templates/coa_attachments.pt")
logger = logging.getLogger("senaite.trimeta.samplefields")
_coa = MessageFactory("senaite.trimeta.coa")


@implementer(IUserPreferredLanguages)
class ReportLanguageRequest(object):
    """Translation context local to a report, never changes the HTTP request."""
    def __init__(self, request, language):
        self._request = request
        self._language = language

    def getPreferredLanguages(self):
        return [self._language]

    def __getattr__(self, name):
        return getattr(self._request, name)

    def __getitem__(self, name):
        return self._request[name]


class CoaValidationMixin(object):
    """Separe validation enregistree et signataire choisi dans la qualite."""

    not_recorded_label = _coa(u"Not recorded")

    COA_RESULTS_TEMPLATE = COA_RESULTS_TEMPLATE
    COA_BODY_TEMPLATE = COA_BODY_TEMPLATE
    COA_HEADER_TEMPLATE = COA_HEADER_TEMPLATE
    COA_INFO_TEMPLATE = COA_INFO_TEMPLATE
    COA_FOOTER_TEMPLATE = COA_FOOTER_TEMPLATE
    COA_DISCREETER_TEMPLATE = COA_DISCREETER_TEMPLATE
    COA_ALERTS_TEMPLATE = COA_ALERTS_TEMPLATE
    COA_INTERPRETATIONS_TEMPLATE = COA_INTERPRETATIONS_TEMPLATE
    COA_REMARKS_TEMPLATE = COA_REMARKS_TEMPLATE
    COA_ATTACHMENTS_TEMPLATE = COA_ATTACHMENTS_TEMPLATE
    _coa_language = None

    def render_trimeta_coa(self, context, language, **options):
        if language not in ('fr', 'en'):
            raise ValueError('Unsupported COA language')
        original_request, original_language = self.request, self._coa_language
        self.request = ReportLanguageRequest(original_request, language)
        self._coa_language = language
        try:
            return self.COA_BODY_TEMPLATE(context, **options)
        finally:
            self.request = original_request
            self._coa_language = original_language

    def coa_text(self, english, french):
        return english if self._coa_language == 'en' else french

    def coa_term(self, value):
        return coa_term(value, self._coa_language)

    def to_localized_time(self, date, **options):
        if not self._coa_language:
            return super(CoaValidationMixin, self).to_localized_time(date, **options)
        if date is None:
            return u""
        try:
            return format_lab_datetime(date, self._coa_language,
                                       options.get("long_format", True),
                                       options.get("time_only", False))
        except Exception:
            logger.exception("COA date formatting failed")
            return super(CoaValidationMixin, self).to_localized_time(date, **options)

    def coa_client_order(self, model):
        sample = model.instance
        return sample.getField("ClientOrderNumber").get(sample) or u"—"

    def coa_manager_signature(self, manager):
        from senaite.trimeta.samplefields.coa.metadata import signature_uri
        return signature_uri(manager.instance)

    def coa_sample_qrcode(self, model):
        from senaite.trimeta.samplefields.coa.qrcode_image import qr_uri
        return qr_uri(model.instance.absolute_url())

    def coa_sample_barcode(self, model):
        from senaite.trimeta.samplefields.coa.barcode import barcode_uri
        return barcode_uri(model.getId())

    def coa_measure(self, value):
        if value is None or value == '':
            return u'—'
        return format_coa_number(value, coa_decimal_mark(self._coa_language))

    def render_header(self, context, **options):
        if self._coa_language:
            return self.COA_HEADER_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_header(context, **options)

    def coa_laboratory_identity(self):
        # L'objet natif Laboratory constitue la source de verite.
        lab = self.laboratory.instance
        return laboratory_identity(
            name=lab.getName(), postal=lab.getPostalAddress(),
            physical=lab.getPhysicalAddress(), phone=laboratory_number(lab, "Phone"),
            fax=laboratory_number(lab, "Fax"), email=lab.getEmailAddress(),
            website=lab.getLabURL())

    def coa_reproduction_notice(self):
        return reproduction_notice(self.coa_laboratory_identity(), self._coa_language)

    def coa_laboratory_footer_lines(self):
        return footer_lines(self.coa_laboratory_identity(),
                            self.coa_text(u"Phone", u"Téléphone"),
                            self.coa_text(u"Fax", u"Fax"))

    def render_info(self, context, **options):
        if self._coa_language:
            return self.COA_INFO_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_info(context, **options)

    def render_footer(self, context, **options):
        if self._coa_language:
            return self.COA_FOOTER_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_footer(context, **options)

    def render_alerts(self, context, **options):
        if self._coa_language:
            return self.COA_ALERTS_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_alerts(context, **options)

    def render_interpretations(self, context, **options):
        if self._coa_language:
            return self.COA_INTERPRETATIONS_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_interpretations(context, **options)

    def render_remarks(self, context, **options):
        if self._coa_language:
            return self.COA_REMARKS_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_remarks(context, **options)

    def render_attachments(self, context, **options):
        if self._coa_language:
            return self.COA_ATTACHMENTS_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_attachments(context, **options)

    def render_discreeter(self, context, **options):
        if self._coa_language:
            return self.COA_DISCREETER_TEMPLATE(context, **options)
        return super(CoaValidationMixin, self).render_discreeter(context, **options)

    @property
    def current_user(self):
        """Masque le mail personnel uniquement dans les donnees du rapport."""
        properties = dict(super(CoaValidationMixin, self).current_user or {})
        properties["email"] = u""
        properties["fullname"] = (properties.get("fullname")
                                  or properties.get("username")
                                  or properties.get("userid") or u"")
        return properties

    def get_coa_result(self, model, analysis):
        try:
            # Ne jamais inventer un resultat nul pour une mesure non saisie.
            raw = analysis.instance.getResult()
            if not to_text(raw).strip() and getattr(model, 'is_provisional', lambda: False)():
                return self.coa_text(u"Pending", u"En attente")
            mark = coa_decimal_mark(self._coa_language, model.decimal_mark)
            value = worksheet_result(analysis.instance, None, mark)
            if value is not None:
                return escape(value)
        except Exception:
            logger.exception("Precision du resultat COA indisponible")
        return model.get_formatted_result(analysis)

    def render_coa_results(self, context, **options):
        return self.COA_RESULTS_TEMPLATE(context, **options)

    def validation_actor_name(self, actor):
        try:
            user = api.get_user(actor)
            fullname = user.getProperty("fullname", "") if user is not None else ""
            return to_text(fullname or actor)
        except Exception:
            logger.exception("Nom du validateur indisponible pour %s", actor)
            return actor

    def get_coa_traceability(self, model):
        """Un seul historique lu pour toutes les dates et acteurs du COA."""
        state, history = "", []
        try:
            sample = model.instance
            state = api.get_review_status(sample)
            history = api.get_review_history(sample)
        except Exception:
            logger.exception("Historique du COA inaccessible")
        return {
            "validation": validation_details(state, history,
                                             self.validation_actor_name),
            "publication": publication_details(state, history,
                                               self.validation_actor_name),
        }

    def get_coa_validation(self, model):
        return self.get_coa_traceability(model)["validation"]

    def get_coa_publication(self, model):
        return self.get_coa_traceability(model)["publication"]

    def coa_generator_name(self):
        user = self.current_user or {}
        return public_person_name(user.get("fullname"), user.get("username"),
                                  user.get("userid"))


@implementer(IReportView)
class TrimetaSingleReportView(CoaValidationMixin, SingleReportView):
    """Rapport d'un echantillon, en-tete au logo du laboratoire."""

    HEADER_TEMPLATE = HEADER_TEMPLATE

    def __init__(self, context, model, request):
        super(TrimetaSingleReportView, self).__init__(model, request)


@implementer(IMultiReportView)
class TrimetaMultiReportView(CoaValidationMixin, MultiReportView):
    """Rapport de plusieurs echantillons, meme en-tete."""

    HEADER_TEMPLATE = HEADER_TEMPLATE

    def __init__(self, context, collection, request):
        super(TrimetaMultiReportView, self).__init__(collection, request)
