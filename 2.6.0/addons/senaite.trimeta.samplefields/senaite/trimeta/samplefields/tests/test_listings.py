# -*- coding: utf-8 -*-
"""
Tests des adaptateurs de listing.

L'essentiel est testable sans site Plone: la discrimination (est-ce que
cet adaptateur s'applique a ce listing ?) et l'insertion ordonnee des
colonnes sont de la logique pure, sur des objets factices.

C'est volontaire. Ces adaptateurs s'executent sur TOUS les listings de
l'application: une discrimination trop large ajouterait une colonne
vide sur des ecrans qui n'ont rien a voir, et une erreur non rattrapee
empecherait le listing de s'afficher.
"""

import logging
import unittest
from collections import OrderedDict
from contextlib import contextmanager

from senaite.core.catalog import SAMPLE_CATALOG

from senaite.trimeta.samplefields.listings.base import BaseListingAdapter
from senaite.trimeta.samplefields.listings.base import insert_column_after
from senaite.trimeta.samplefields.listings.base import show_in_all_states
from senaite.trimeta.samplefields.listings.instruments import (
    InstrumentMaintenanceAdapter, maintenance_type_value)
from senaite.trimeta.samplefields.listings.reports import (
    ReportsListingAdapter)
from senaite.trimeta.samplefields.listings.samples import (
    SamplesListingAdapter)
from senaite.trimeta.samplefields.listings.worksheets import (
    WorksheetAnalysesAdapter)


class FakeListing(object):
    """Vue de listing minimale, suffisante pour before_render."""

    def __init__(self, portal_type=None, columns=None, review_states=None):
        self.contentFilter = {}
        if portal_type is not None:
            self.contentFilter["portal_type"] = portal_type
        self.columns = OrderedDict(columns or [])
        self.review_states = review_states or []


@contextmanager
def capture_logs(name, level=logging.ERROR):
    """Capture les enregistrements d'un logger, sur Python 2 comme 3.

    unittest.assertLogs n'existe qu'a partir de Python 3.4, et le
    container SENAITE deploye tourne en Python 2.7.

    Capturer sert deux buts: verifier que l'incident est bien trace, et
    eviter que la pile d'appels ne s'affiche au milieu d'une execution
    de tests reussie.
    """
    logger = logging.getLogger(name)
    records = []

    class _Collector(logging.Handler):
        def emit(self, record):
            records.append(record)

    handler = _Collector()
    previous_level = logger.level
    previous_propagate = logger.propagate
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    try:
        yield records
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)
        logger.propagate = previous_propagate


class FakeBrain(object):
    """Brain de catalogue minimal."""

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


class TestInsertColumnAfter(unittest.TestCase):

    def make_columns(self):
        return OrderedDict([
            ("getId", {}),
            ("Client", {}),
            ("State", {}),
        ])

    def test_inserts_at_the_right_place(self):
        columns = self.make_columns()
        insert_column_after(columns, "getId", "SampleCode", {"title": "x"})
        self.assertEqual(list(columns.keys()),
                         ["getId", "SampleCode", "Client", "State"])

    def test_preserves_the_other_definitions(self):
        columns = self.make_columns()
        columns["Client"] = {"title": "Client"}
        insert_column_after(columns, "getId", "SampleCode", {"title": "x"})
        self.assertEqual(columns["Client"], {"title": "Client"})

    def test_appends_when_anchor_is_missing(self):
        """Une colonne d'ancrage absente ne doit pas faire perdre la
        nouvelle colonne."""
        columns = self.make_columns()
        insert_column_after(columns, "Inexistant", "SampleCode", {})
        self.assertIn("SampleCode", columns)
        self.assertEqual(list(columns.keys())[-1], "SampleCode")

    def test_is_idempotent(self):
        columns = self.make_columns()
        insert_column_after(columns, "getId", "SampleCode", {"title": "a"})
        insert_column_after(columns, "getId", "SampleCode", {"title": "b"})
        self.assertEqual(list(columns.keys()).count("SampleCode"), 1)
        self.assertEqual(columns["SampleCode"]["title"], "a")


class TestShowInAllStates(unittest.TestCase):

    def test_column_added_to_every_filter(self):
        listing = FakeListing(review_states=[
            {"id": "default", "columns": ["getId"]},
            {"id": "received", "columns": ["getId", "State"]},
        ])
        show_in_all_states(listing, "SampleCode")
        for state in listing.review_states:
            self.assertIn("SampleCode", state["columns"])

    def test_no_duplicate(self):
        listing = FakeListing(review_states=[
            {"id": "default", "columns": ["getId", "SampleCode"]},
        ])
        show_in_all_states(listing, "SampleCode")
        self.assertEqual(
            listing.review_states[0]["columns"].count("SampleCode"), 1)

    def test_filters_without_columns_are_left_alone(self):
        """Un filtre sans cle "columns" herite des colonnes par defaut:
        lui en imposer une liste le figerait."""
        listing = FakeListing(review_states=[{"id": "all"}])
        show_in_all_states(listing, "SampleCode")
        self.assertNotIn("columns", listing.review_states[0])


class TestDiscrimination(unittest.TestCase):
    """Chaque adaptateur ne doit agir que sur son propre ecran."""

    def applies(self, adapter_class, portal_type):
        listing = FakeListing(portal_type=portal_type)
        return adapter_class(listing, None).applies()

    def test_samples_adapter_scope(self):
        self.assertTrue(
            self.applies(SamplesListingAdapter, "AnalysisRequest"))
        self.assertFalse(self.applies(SamplesListingAdapter, "Analysis"))
        self.assertFalse(self.applies(SamplesListingAdapter, "ARReport"))
        self.assertFalse(self.applies(SamplesListingAdapter, "Client"))

    def test_worksheet_adapter_scope(self):
        self.assertTrue(
            self.applies(WorksheetAnalysesAdapter, "Analysis"))
        self.assertTrue(
            self.applies(WorksheetAnalysesAdapter, "DuplicateAnalysis"))
        self.assertFalse(
            self.applies(WorksheetAnalysesAdapter, "AnalysisRequest"))

    def test_worksheet_grid_filters_without_portal_type(self):
        """La grille de saisie d'une Work Sheet filtre sur getWorksheetUID,
        sans portal_type: seul l'adaptateur Work Sheet doit s'y appliquer."""
        listing = FakeListing()
        listing.contentFilter = {"getWorksheetUID": "abc",
                                 "sort_on": "sortable_title"}
        self.assertTrue(WorksheetAnalysesAdapter(listing, None).applies())
        self.assertFalse(SamplesListingAdapter(listing, None).applies())
        self.assertFalse(ReportsListingAdapter(listing, None).applies())

    def test_reports_adapter_scope(self):
        self.assertTrue(self.applies(ReportsListingAdapter, "ARReport"))
        self.assertFalse(
            self.applies(ReportsListingAdapter, "AnalysisRequest"))

    def test_listing_without_portal_type_is_skipped(self):
        """Certains listings ne filtrent pas par type: ne rien supposer
        plutot que d'ajouter une colonne au hasard."""
        listing = FakeListing()
        self.assertFalse(SamplesListingAdapter(listing, None).applies())

    def test_samples_listing_filters_on_catalog_only(self):
        """senaite.core SamplesView: sample_catalog, sans portal_type."""
        listing = FakeListing()
        listing.catalog = SAMPLE_CATALOG
        listing.contentFilter = {"sort_on": "created", "isRootAncestor": True}
        self.assertTrue(SamplesListingAdapter(listing, None).applies())
        self.assertFalse(WorksheetAnalysesAdapter(listing, None).applies())
        self.assertFalse(ReportsListingAdapter(listing, None).applies())

    def test_unknown_catalog_without_portal_type_is_skipped(self):
        listing = FakeListing()
        listing.catalog = "portal_catalog"
        self.assertFalse(SamplesListingAdapter(listing, None).applies())

    def test_portal_type_as_a_list(self):
        listing = FakeListing(portal_type=["AnalysisRequest", "Batch"])
        self.assertTrue(SamplesListingAdapter(listing, None).applies())


class TestSamplesColumns(unittest.TestCase):

    def make_listing(self):
        return FakeListing(
            portal_type="AnalysisRequest",
            columns=[("getId", {}), ("Client", {})],
            review_states=[{"id": "default", "columns": ["getId"]}],
        )

    def test_columns_are_added_in_order(self):
        listing = self.make_listing()
        SamplesListingAdapter(listing, None).before_render()
        self.assertEqual(list(listing.columns.keys()),
                         ["getId", "SampleCode", "Lot", "Client"])

    def test_columns_are_sortable_on_a_real_index(self):
        """Une colonne declaree triable sans index derriere produit un
        tri qui ne trie rien."""
        listing = self.make_listing()
        SamplesListingAdapter(listing, None).before_render()
        self.assertEqual(listing.columns["SampleCode"]["index"],
                         "getSampleCode")
        self.assertEqual(listing.columns["Lot"]["index"],
                         "getClientSampleID")

    def test_columns_visible_in_every_filter(self):
        listing = self.make_listing()
        SamplesListingAdapter(listing, None).before_render()
        columns = listing.review_states[0]["columns"]
        self.assertIn("SampleCode", columns)
        self.assertIn("Lot", columns)

    def test_values_come_from_catalog_metadata(self):
        """Pas de reveil d'objet: les deux valeurs sont lues sur le
        brain, sinon la liste devient lente."""
        listing = self.make_listing()
        adapter = SamplesListingAdapter(listing, None)
        adapter.before_render()
        brain = FakeBrain(getSampleCode="ECH-0007",
                          getClientSampleID="LOT-42")
        item = adapter.folder_item(brain, {}, 0)
        self.assertEqual(item["SampleCode"], "ECH-0007")
        self.assertEqual(item["Lot"], "LOT-42")

    def test_missing_metadata_gives_empty_cells(self):
        listing = self.make_listing()
        adapter = SamplesListingAdapter(listing, None)
        adapter.before_render()
        item = adapter.folder_item(FakeBrain(), {}, 0)
        self.assertEqual(item["SampleCode"], "")
        self.assertEqual(item["Lot"], "")

    def test_none_metadata_gives_empty_cells(self):
        listing = self.make_listing()
        adapter = SamplesListingAdapter(listing, None)
        adapter.before_render()
        brain = FakeBrain(getSampleCode=None, getClientSampleID=None)
        item = adapter.folder_item(brain, {}, 0)
        self.assertEqual(item["SampleCode"], "")
        self.assertEqual(item["Lot"], "")


class TestWorksheetColumn(unittest.TestCase):

    def test_column_is_added_but_id_is_kept(self):
        """Le cahier des charges dit "remplacer ou ajouter": on ajoute,
        pour ne pas perdre le lien de navigation vers l'echantillon."""
        listing = FakeListing(
            portal_type="Analysis",
            columns=[("getId", {}), ("Result", {})],
        )
        WorksheetAnalysesAdapter(listing, None).before_render()
        self.assertIn("getId", listing.columns)
        self.assertEqual(list(listing.columns.keys()),
                         ["getId", "SampleCode", "Result"])

    def test_column_follows_position_in_worksheet_grid(self):
        """Colonnes reelles de bika.lims.browser.worksheet.views.analyses."""
        listing = FakeListing(
            columns=[("Pos", {}), ("Service", {}), ("Result", {})],
            review_states=[{"id": "default",
                            "columns": ["Pos", "Service", "Result"]}],
        )
        listing.contentFilter = {"getWorksheetUID": "abc"}
        WorksheetAnalysesAdapter(listing, None).before_render()
        self.assertEqual(list(listing.columns.keys()),
                         ["Pos", "SampleCode", "Service", "Result"])
        self.assertIn("SampleCode", listing.review_states[0]["columns"])

    def test_column_is_not_sortable(self):
        """Aucun index de code echantillon n'existe sur le catalogue des
        analyses: annoncer un tri serait mentir a l'utilisateur."""
        listing = FakeListing(portal_type="Analysis",
                              columns=[("getId", {})])
        WorksheetAnalysesAdapter(listing, None).before_render()
        self.assertFalse(listing.columns["SampleCode"]["sortable"])


class FakeField(object):
    def __init__(self, value):
        self.value = value

    def get(self, instance):
        return self.value


class FakeSample(object):
    def __init__(self, code, lot, sample_id="VAN-0001"):
        self.code = code
        self.lot = lot
        self.sample_id = sample_id

    def getId(self):
        return self.sample_id

    def getField(self, name):
        return FakeField(self.code) if name == "SampleCode" else None

    def getClientSampleID(self):
        return self.lot


class TestReportsColumns(unittest.TestCase):
    """Colonnes reelles de bika.lims.browser.publish.reports_listing."""

    def make_listing(self):
        return FakeListing(
            portal_type="ARReport",
            columns=[("Info", {}), ("AnalysisRequest", {}),
                     ("Batch", {"title": "Batch"}), ("State", {}),
                     ("PDF", {})],
            review_states=[{"id": "default",
                            "columns": ["Info", "AnalysisRequest", "Batch",
                                        "State", "PDF"]}],
        )

    def test_columns_follow_the_primary_sample(self):
        listing = self.make_listing()
        ReportsListingAdapter(listing, None).before_render()
        self.assertEqual(list(listing.columns.keys()),
                         ["Info", "AnalysisRequest", "SampleCode", "Lot",
                          "TrimetaGeneration", "Batch", "State", "PDF"])
        self.assertIn("Lot", listing.review_states[0]["columns"])

    def test_native_batch_column_is_hidden_by_default(self):
        """Traduite "Lot", elle affichait le lot de travail, toujours vide."""
        listing = self.make_listing()
        ReportsListingAdapter(listing, None).before_render()
        self.assertIs(listing.columns["Batch"]["toggle"], False)

    def test_status_and_creation_columns_are_named_without_changing_their_settings(self):
        listing = self.make_listing()
        listing.columns['Date'] = {'title':'old date','index':'created'}
        listing.columns['PublishedBy'] = {'title':'old author','sortable':False}
        ReportsListingAdapter(listing,None).before_render()
        self.assertEqual(listing.columns['State']['title'],'Sample state')
        self.assertEqual(listing.columns['Date']['title'],'Generation date')
        self.assertEqual(listing.columns['PublishedBy']['title'],'Generated by')
        self.assertEqual(listing.columns['Date']['index'],'created')
        self.assertIs(listing.columns['PublishedBy']['sortable'],False)

    def test_lot_and_code_come_from_the_sample(self):
        listing = self.make_listing()
        adapter = ReportsListingAdapter(listing, None)
        adapter.before_render()
        adapter.get_cached_sample = lambda uid: FakeSample("ECH-1", "LOT-1")
        item = adapter.folder_item(FakeBrain(getAnalysisRequestUID="u1"), {}, 0)
        self.assertEqual(item["SampleCode"], "ECH-1")
        self.assertEqual(item["Lot"], "LOT-1")

    def test_report_generation_does_not_renumber_archives(self):
        adapter = ReportsListingAdapter(self.make_listing(), None)
        adapter.before_render()
        adapter.get_cached_sample = lambda uid: FakeSample("ECH-1", "LOT-1")
        report = FakeBrain(getAnalysisRequestUID="u1")
        self.assertEqual(adapter.folder_item(report, {}, 0)["TrimetaGeneration"], "")
        report._trimeta_generation = ("fr", 2)
        self.assertEqual(adapter.folder_item(report, {}, 0)["TrimetaGeneration"], "FR-2")

    def test_unknown_sample_gives_empty_cells(self):
        listing = self.make_listing()
        adapter = ReportsListingAdapter(listing, None)
        adapter.before_render()
        adapter.get_cached_sample = lambda uid: None
        item = adapter.folder_item(FakeBrain(getAnalysisRequestUID="u1"), {}, 0)
        self.assertEqual(item["Lot"], "")


class FakeTask(object):
    def __init__(self, value):
        self.value = value

    def getType(self):
        return self.value


class FakeInstrument(object):
    """Contexte du listing: traduit un msgid comme le ferait Plone."""

    LABELS = {"Repair": u"Réparation", "Preventive": u"Préventif"}

    def translate(self, msgid):
        return self.LABELS.get(msgid, msgid)


class TestInstrumentMaintenanceType(unittest.TestCase):

    def setUp(self):
        from senaite.trimeta.samplefields.listings import instruments
        self.original_get_object = instruments.api.get_object
        instruments.api.get_object = lambda obj: obj

    def tearDown(self):
        from senaite.trimeta.samplefields.listings import instruments
        instruments.api.get_object = self.original_get_object

    """senaite.core affichait obj.getType()[0], soit "R" ou "P"."""

    def make_adapter(self, context=None):
        listing = FakeListing(portal_type="InstrumentMaintenanceTask",
                              columns=[("Title", {}), ("getType", {})])
        listing.context = context
        return InstrumentMaintenanceAdapter(listing, context)

    def test_applies_only_to_maintenance_tasks(self):
        self.assertTrue(self.make_adapter().applies())
        other = FakeListing(portal_type="InstrumentCalibration")
        self.assertFalse(InstrumentMaintenanceAdapter(other, None).applies())

    def test_full_translated_label(self):
        adapter = self.make_adapter(FakeInstrument())
        item = adapter.folder_item(FakeTask("Repair"), {"getType": "R"}, 0)
        self.assertEqual(item["getType"], u"Réparation")

    def test_legacy_list_value(self):
        adapter = self.make_adapter(FakeInstrument())
        item = adapter.folder_item(FakeTask(["Preventive"]), {}, 0)
        self.assertEqual(item["getType"], u"Préventif")

    def test_without_translation_keeps_the_whole_word(self):
        item = self.make_adapter().folder_item(FakeTask("Repair"), {}, 0)
        self.assertEqual(item["getType"], "Repair")

    def test_empty_type_gives_empty_cell(self):
        item = self.make_adapter(FakeInstrument()).folder_item(
            FakeTask(None), {"getType": "N"}, 0)
        self.assertEqual(item["getType"], "")

    def test_value_normalisation(self):
        self.assertEqual(maintenance_type_value(" Repair "), "Repair")
        self.assertEqual(maintenance_type_value([]), "")
        self.assertEqual(maintenance_type_value(None), "")


class TestReportsExport(unittest.TestCase):
    """Export CSV de la liste des rapports.

    L'export de senaite.app.listing ne prend que les colonnes AFFICHEES,
    et lit `item[cle]`, jamais le HTML de `item["replace"]`.
    """

    def make_adapter(self):
        listing = TestReportsColumns("test_columns_follow_the_primary_sample").make_listing()
        adapter = ReportsListingAdapter(listing, None)
        adapter.before_render()
        adapter.get_cached_sample = lambda uid: FakeSample(
            "ECH-1", "LOT-1", "VAN-0005")
        return listing, adapter

    def test_info_column_is_hidden_by_default(self):
        """Sa valeur est du HTML: l'export la recopiait en 1re colonne."""
        listing, _adapter = self.make_adapter()
        self.assertIs(listing.columns["Info"]["toggle"], False)

    def test_visible_info_exports_its_absolute_url_and_keeps_the_native_icon(self):
        listing, adapter = self.make_adapter()
        class Context(object):
            def absolute_url(self):
                return 'http://lims/client-1'
        listing.context = Context()
        markup = '<a href="analysisreport_info?report_uid=u1&amp;mode=info"><i>Info</i></a>'
        item = {'Info': markup, 'url':'http://lims/client-1/sample/report-1'}
        adapter.folder_item(FakeBrain(getAnalysisRequestUID='u1'),item,0)
        self.assertEqual(item['Info'],'http://lims/client-1/analysisreport_info?report_uid=u1&mode=info')
        self.assertEqual(item['replace']['Info'],markup)

    def test_existing_info_display_override_is_preserved(self):
        _listing, adapter = self.make_adapter()
        markup = '<a href="http://lims/info">Info</a>'
        item = {'Info':'<span>old icon</span>','replace':{'Info':markup}}
        adapter.folder_item(FakeBrain(getAnalysisRequestUID='u1'),item,0)
        self.assertEqual(item['Info'],'http://lims/info')
        self.assertEqual(item['replace']['Info'],markup)

    def test_info_without_a_link_exports_no_html(self):
        _listing, adapter = self.make_adapter()
        item = {'Info':'<span>Info</span>'}
        adapter.folder_item(FakeBrain(getAnalysisRequestUID='u1'),item,0)
        self.assertEqual(item['Info'],'')
        self.assertEqual(item['replace']['Info'],'<span>Info</span>')

    def test_plain_info_value_is_not_changed(self):
        _listing, adapter = self.make_adapter()
        item = {'Info':'http://lims/info'}
        adapter.folder_item(FakeBrain(getAnalysisRequestUID='u1'),item,0)
        self.assertEqual(item['Info'],'http://lims/info')

    def test_primary_sample_and_pdf_are_exported(self):
        _listing, adapter = self.make_adapter()
        item = {"url": "http://lims/rapport-1",
                "replace": {"PDF": "<a href='#'>PDF</a>"}}
        adapter.folder_item(FakeBrain(getAnalysisRequestUID="u1"), item, 0)
        self.assertEqual(item["AnalysisRequest"], "VAN-0005")
        self.assertEqual(item["PDF"], "http://lims/rapport-1/download_pdf")

    def test_report_without_file_gets_no_address(self):
        """Pas de lien de telechargement: on n'invente pas d'adresse."""
        _listing, adapter = self.make_adapter()
        item = {"url": "http://lims/rapport-1", "replace": {}}
        adapter.folder_item(FakeBrain(getAnalysisRequestUID="u1"), item, 0)
        self.assertEqual(item["PDF"], "")

    def test_existing_values_are_kept(self):
        _listing, adapter = self.make_adapter()
        item = {"url": "http://lims/rapport-1", "AnalysisRequest": "VAN-9999",
                "PDF": "deja rempli", "replace": {}}
        adapter.folder_item(FakeBrain(getAnalysisRequestUID="u1"), item, 0)
        self.assertEqual(item["AnalysisRequest"], "VAN-9999")
        self.assertEqual(item["PDF"], "deja rempli")


class TestFailureIsolation(unittest.TestCase):
    """Un adaptateur cassé ne doit jamais empêcher un listing de
    s'afficher: mieux vaut une colonne vide qu'un écran d'erreur."""

    class BrokenAdapter(BaseListingAdapter):
        portal_types = ("AnalysisRequest",)

        def add_columns(self):
            raise RuntimeError("colonnes cassees")

        def fill_item(self, obj, item, index):
            raise RuntimeError("remplissage casse")

    # Avaler une erreur en silence serait pire que la laisser passer:
    # la colonne disparaitrait sans que personne ne sache pourquoi. On
    # verifie donc les deux moities du contrat -- le listing survit ET
    # l'incident est trace.
    LOGGER = "senaite.trimeta.samplefields"

    def test_before_render_swallows_errors(self):
        listing = FakeListing(portal_type="AnalysisRequest")
        with capture_logs(self.LOGGER) as records:
            self.BrokenAdapter(listing, None).before_render()
        self.assertEqual(len(records), 1)
        self.assertIn("colonnes cassees", str(records[0].exc_info[1]))

    def test_folder_item_returns_the_item_unchanged(self):
        listing = FakeListing(portal_type="AnalysisRequest")
        adapter = self.BrokenAdapter(listing, None)
        with capture_logs(self.LOGGER) as records:
            item = adapter.folder_item(FakeBrain(), {"existing": 1}, 0)
        self.assertEqual(item, {"existing": 1})
        self.assertEqual(len(records), 1)
        self.assertIn("remplissage casse", str(records[0].exc_info[1]))


def test_suite():
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for case in (TestInsertColumnAfter, TestShowInAllStates,
                 TestDiscrimination, TestSamplesColumns,
                 TestWorksheetColumn, TestReportsColumns, TestReportsExport,
                 TestInstrumentMaintenanceType, TestFailureIsolation):
        suite.addTest(loader.loadTestsFromTestCase(case))
    return suite
