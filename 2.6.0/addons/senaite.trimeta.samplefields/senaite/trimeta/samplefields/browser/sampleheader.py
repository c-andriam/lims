# -*- coding: utf-8 -*-
"""C05: vue native conservee, seul le gabarit de presentation change."""
import transaction
from AccessControl import Unauthorized
from plone.protect import PostOnly
from senaite.trimeta.samplefields.security.resolver import protect_read
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from zope.i18nmessageid import MessageFactory
from senaite.trimeta.samplefields.qualitydata.chronology import validation_errors, VALIDATED_FIELDS, submitted_values
from zope.i18n import translate
from senaite.trimeta.samplefields.browser.sample_decimal import (
    SAMPLE_DECIMAL_FIELDS, display_decimal, normalize_sample_decimal)
from senaite.core.browser.viewlets.sampleheader import SampleHeaderViewlet
from senaite.trimeta.samplefields.qualitydata.extender import get_section_map, INSTRUMENT_CHECKS
from senaite.trimeta.samplefields.qualitydata.presentation import (
    partition_quality_fields, instrument_rows, visible_nonconformities)


class TrimetaSampleHeaderViewlet(SampleHeaderViewlet):
    template = ViewPageTemplateFile("templates/sampleheader.pt")

    def handle_form_submit(self, request=None):
        # Validate the combined values, not each field against stale data.
        if request is None or not any(name in request.form for name in VALIDATED_FIELDS):
            return super(TrimetaSampleHeaderViewlet, self).handle_form_submit(request)
        PostOnly(request)
        if not self.is_edit_allowed():
            raise Unauthorized("Sample header is read-only")
        protect_read(self.context)
        for name in VALIDATED_FIELDS:
            if name in request.form:
                field = self.fields.get(name)
                if field is None or not field.checkPermission("edit", self.context):
                    raise Unauthorized("Quality field is read-only")
        messages = MessageFactory("senaite.trimeta.samplefields")
        try:
            changes = submitted_values(request.form)
        except ValueError as error:
            return {str(error): u"Date invalide / Invalid date"}
        invalid = validation_errors(self.context, changes, names=changes)
        if invalid:
            return dict((name, translate(messages(message), context=request))
                        for name, message in invalid.items())

        point = transaction.savepoint(optimistic=True)
        self._deferred_status = []
        try:
            errors = super(TrimetaSampleHeaderViewlet, self).handle_form_submit(request)
            if errors:
                point.rollback()
                return errors
            invalid = validation_errors(self.context, names=request.form.keys())
            if invalid:
                point.rollback()
                messages = MessageFactory("senaite.trimeta.samplefields")
                return dict((name, translate(messages(message), context=request))
                            for name, message in invalid.items())
            messages = self._deferred_status
            self._deferred_status = None
            for text, level in messages:
                self.add_status_message(text, level)
            return errors
        except Exception:
            try:
                point.rollback()
            except Exception:
                transaction.doom()
                raise
            raise
        finally:
            self._deferred_status = None

    def add_status_message(self, message, level="info"):
        pending = getattr(self, "_deferred_status", None)
        if pending is not None:
            pending.append((message, level))
            return
        return super(TrimetaSampleHeaderViewlet, self).add_status_message(message, level)

    def reagent_links_url(self):
        from .reagent_links import visible
        if visible(self.context):
            return self.context.absolute_url() + "/@@trimeta-reagent-links"

    def excel_token(self):
        from plone.protect import createToken
        from .sample_excel import allowed
        if allowed(self.context):
            return createToken()

    def final_approval_form(self):
        from .final_approval import approval_form
        return approval_form(self.context)

    def get_field_value(self, field, form):
        value = super(TrimetaSampleHeaderViewlet, self).get_field_value(field, form)
        return normalize_sample_decimal(field.getName(), value)

    def get_field_html(self, field, mode="view"):
        html = super(TrimetaSampleHeaderViewlet, self).get_field_html(field, mode=mode)
        if (html is not None or mode != "view"
                or field.getName() not in SAMPLE_DECIMAL_FIELDS
                or not field.checkPermission("view", self.context)):
            return html
        # Seules les valeurs decimales controlees peuvent devenir du HTML.
        # Les champs vides ou inhabituels gardent le widget natif.
        accessor = field.getAccessor(self.context)
        if accessor is not None:
            return display_decimal(accessor())
        return html

    def get_field_label(self, field, mode="view"):
        label = super(TrimetaSampleHeaderViewlet, self).get_field_label(field, mode=mode)
        if field.getName() in ("TechSampleWeight", "Receptionist"):
            return translate(label, context=self.request)
        return label

    def get_configuration(self):
        config = super(TrimetaSampleHeaderViewlet, self).get_configuration()
        sections = [(sid, translate(title, context=self.request), names)
                    for sid, title, names in get_section_map()]
        selected = set(config.get("prominent_fields") or ())
        selected.update(config.get("standard_fields") or ())
        fields = self.fields
        available = []
        for _sid, _title, names in sections:
            for name in names:
                field = fields.get(name)
                if name not in selected or field is None:
                    continue
                # Ne pas faire apparaitre de donnees ni de labels
                # pour un champ que l'utilisateur ne peut pas lire.
                if not field.checkPermission("view", self.context):
                    continue
                if self.get_field_mode(field) in ("view", "edit"):
                    available.append(name)
        config = partition_quality_fields(config, sections, available)
        names = next((names for sid, title, names in config["quality_sections"]
                      if sid == "instruments"), [])
        checks = [(prefix, translate(label, context=self.request))
                  for prefix, label in INSTRUMENT_CHECKS]
        config["instrument_rows"] = instrument_rows(checks, names)
        config["nok_count"] = len(visible_nonconformities(
            config["quality_sections"], checks,
            lambda name: fields[name].get(self.context)))
        return config
