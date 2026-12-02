# -*- coding: utf-8 -*-
"""C05: vue native conservee, seul le gabarit de presentation change."""
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from zope.i18n import translate
from senaite.core.browser.viewlets.sampleheader import SampleHeaderViewlet
from senaite.trimeta.samplefields.qualitydata.extender import get_section_map, INSTRUMENT_CHECKS
from senaite.trimeta.samplefields.qualitydata.presentation import partition_quality_fields, instrument_rows


class TrimetaSampleHeaderViewlet(SampleHeaderViewlet):
    template = ViewPageTemplateFile("templates/sampleheader.pt")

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
        return config
