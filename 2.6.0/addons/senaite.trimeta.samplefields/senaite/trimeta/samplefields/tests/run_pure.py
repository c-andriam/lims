# -*- coding: utf-8 -*-
"""Execute les tests qui n'ont besoin ni de Zope ni de SENAITE.

    python senaite/trimeta/samplefields/tests/run_pure.py
    make test-pure          (depuis 2.6.0/)

Une bonne partie de l'add-on est de la logique pure: la declaration des
champs, les vocabulaires, la normalisation d'index, l'insertion ordonnee
de colonnes, la discrimination des adaptateurs de listing. Ce harnais
remplace les quelques symboles SENAITE importes par des doublures, ce
qui permet de verifier cette logique en une fraction de seconde, sur
n'importe quel poste, sans monter de container.

CE HARNAIS NE REMPLACE PAS `make test`.

Il ne prouve pas que l'add-on fonctionne dans SENAITE: les doublures
sont des approximations. Les tests d'installation du profil, de
catalogue, de schema sur un echantillon reel et de suggestions ont
besoin d'un vrai site et ne tournent que dans le container.

Si une doublure derive de la realite, l'import echoue bruyamment plutot
que de laisser passer un test faux: c'est pour cela qu'elles sont
volontairement minimales.
"""
import importlib.util
from copy import deepcopy
import os
import sys
import types
import unittest

# Racine du paquet: le repertoire parent de tests/
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_module(name, **attrs):
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    sys.modules[name] = module
    return module


# --------------------------------------------------------------------
# Doublures
# --------------------------------------------------------------------

class StubWidget(object):
    def copy(self):
        return deepcopy(self)

    def __init__(self, **kwargs):
        self.label = kwargs.get("label")
        self.description = kwargs.get("description")
        self.visible = kwargs.get("visible")
        self.__dict__.update(kwargs)


class StubField(object):
    """Reproduit le contrat Archetypes utilise par les tests."""

    def __init__(self, name, **kwargs):
        self._name = name
        self.required = kwargs.get("required", False)
        self.schemata = kwargs.get("schemata", "default")
        self.widget = kwargs.get("widget")
        self.vocabulary = kwargs.get("vocabulary")
        self.mode = kwargs.get("mode", "rw")
        self.__dict__.update(
            {k: v for k, v in kwargs.items()
             if k not in ("required", "schemata", "widget", "vocabulary",
                          "mode")})

    def getName(self):
        return self._name

    def copy(self):
        return deepcopy(self)


def install_stubs():
    def implementer(*interfaces):
        return lambda cls: cls

    class Interface(object):
        pass

    def adapts(*interfaces):
        return None

    def indexer(*interfaces):
        return lambda fn: fn

    def MessageFactory(domain):
        def factory(text, **kwargs):
            return text
        return factory

    zodb = make_module("ZODB")
    zodb.POSException = make_module("ZODB.POSException",
                                    ConflictError=type("ConflictError", (Exception,), {}))

    zope = make_module("zope")
    zope.interface = make_module("zope.interface",
                                 implementer=implementer,
                                 Interface=Interface)
    zope.component = make_module("zope.component", adapts=adapts)
    zope.i18nmessageid = make_module("zope.i18nmessageid",
                                     MessageFactory=MessageFactory)

    class SecurityInfo(object):
        def declarePublic(self, *names):
            pass
    class Unauthorized(Exception):
        pass

    make_module(
        "AccessControl",
        ClassSecurityInfo=SecurityInfo,
        Unauthorized=Unauthorized,
    )

    products = make_module("Products")
    archetypes = make_module("Products.Archetypes")
    products.Archetypes = archetypes
    archetypes.public = make_module(
        "Products.Archetypes.public",
        StringField=StubField,
        FixedPointField=StubField,
        TextField=StubField,
        SelectionWidget=StubWidget,
        StringWidget=StubWidget,
        DecimalWidget=StubWidget,
        TextAreaWidget=StubWidget,
        DisplayList=lambda items: list(items),
    )

    at_ext = make_module("archetypes")
    at_ext.schemaextender = make_module("archetypes.schemaextender")
    # ExtensionField doit etre une classe distincte d'object, sinon
    # `class X(ExtensionField, StubField)` n'a pas de MRO coherent.
    class StubExtensionField(object):
        pass

    make_module("archetypes.schemaextender.field",
                ExtensionField=StubExtensionField)
    make_module("archetypes.schemaextender.interfaces",
                IOrderableSchemaExtender=Interface,
                ISchemaModifier=Interface)

    class FakeAPI(object):
        @staticmethod
        def get_object(obj):
            return obj

        @staticmethod
        def get_uid(obj):
            return getattr(obj, "uid", None)

        @staticmethod
        def get_object_by_uid(uid):
            raise LookupError(uid)

    bika = make_module("bika")
    bika.lims = make_module("bika.lims", api=FakeAPI(),
                            senaiteMessageFactory=lambda msgid: msgid)
    make_module("bika.lims.interfaces", IAnalysisRequest=Interface, IAnalysis=Interface,
                IInstrument=Interface, IInstrumentCalibration=Interface)
    make_module("bika.lims.browser")
    make_module("bika.lims.browser.analyses", AnalysesView=type("AnalysesView", (object,), {}))
    make_module("senaite.core.browser.samples.multi_results_classic",
                MultiResultsClassicView=type("MultiResultsClassicView", (object,), {}))
    make_module("senaite.core.browser.samples.multi_results_transposed",
                MultiResultsTransposedView=type("MultiResultsTransposedView", (object,), {}))
    make_module("bika.lims.browser.analysisrequest")
    make_module("bika.lims.browser.analysisrequest.tables",
                LabAnalysesTable=type("LabAnalysesTable", (object,), {}),
                FieldAnalysesTable=type("FieldAnalysesTable", (object,), {}),
                QCAnalysesTable=type("QCAnalysesTable", (object,), {}))
    make_module("bika.lims.browser.fields", UIDReferenceField=StubField)
    make_module("bika.lims.browser.widgets", DateTimeWidget=StubWidget)

    senaite = make_module("senaite")
    senaite.app = make_module("senaite.app")
    senaite.app.listing = make_module("senaite.app.listing")
    make_module("senaite.app.listing.interfaces",
                IListingViewAdapter=Interface,
                IListingView=Interface)

    senaite.core = make_module("senaite.core")
    senaite.core.__path__ = []
    make_module("senaite.core.permissions", ManageAnalysisRequests="manage", ViewResults="results")
    make_module("senaite.core.api")
    make_module("senaite.core.api.catalog",
                get_catalog=lambda name: None,
                get_indexes=lambda cat: [],
                get_columns=lambda cat: [],
                get_index=lambda cat, idx: None,
                add_index=lambda *a, **k: True,
                add_column=lambda *a, **k: True)
    make_module("senaite.core.catalog",
                CONTACT_CATALOG="contact_catalog",
                ANALYSIS_CATALOG="analysis_catalog",
                SAMPLE_CATALOG="sample_catalog")
    make_module("senaite.core.browser")
    make_module("senaite.core.browser.fields")
    make_module("senaite.core.browser.fields.datetime",
                DateTimeField=StubField)
    make_module("senaite.core.browser.widgets")
    make_module("senaite.core.browser.widgets.referencewidget",
                ReferenceWidget=StubWidget)
    make_module("senaite.core.browser.widgets.selectotherwidget",
                SelectOtherWidget=StubWidget)

    make_module("plone")
    make_module("plone.indexer", indexer=indexer)


def install_package_shims():
    trimeta = make_module("senaite.trimeta")
    sys.modules["senaite"].trimeta = trimeta
    samplefields = make_module("senaite.trimeta.samplefields",
                               PRODUCT_NAME="senaite.trimeta.samplefields")
    samplefields.__path__ = [ROOT]
    trimeta.samplefields = samplefields
    # Les modules de test importent tests.base et tests.utils, qui
    # exigent un site Plone. On les remplace par des coquilles: seules
    # les classes de test PURES sont executees ici.
    tests = make_module("senaite.trimeta.samplefields.tests")
    tests.__path__ = [os.path.join(ROOT, "tests")]
    samplefields.tests = tests
    make_module("senaite.trimeta.samplefields.tests.base",
                TrimetaTestCase=unittest.TestCase)
    make_module("senaite.trimeta.samplefields.tests.utils",
                SampleFactory=object)

    for sub in ("listings", "qualitydata", "dashboard", "coa", "worksheet", "browser"):
        module = make_module(
            "senaite.trimeta.samplefields.{}".format(sub))
        module.__path__ = [os.path.join(ROOT, sub)]
        setattr(samplefields, sub, module)


def load(dotted, relpath):
    path = os.path.join(ROOT, relpath)
    spec = importlib.util.spec_from_file_location(dotted, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[dotted] = module
    spec.loader.exec_module(module)
    parent_name, _, leaf = dotted.rpartition(".")
    if parent_name in sys.modules:
        setattr(sys.modules[parent_name], leaf, module)
    return module


P = "senaite.trimeta.samplefields."

MODULES = [
    (P + "inventory", "inventory.py"),
    (P + "vocabularies", "vocabularies.py"),
    (P + "indexers", "indexers.py"),
    (P + "extender", "extender.py"),
    (P + "qualitydata.vocabularies", "qualitydata/vocabularies.py"),
    (P + "qualitydata.fields", "qualitydata/fields.py"),
    (P + "qualitydata.extender", "qualitydata/extender.py"),
    (P + "qualitydata.chronology", "qualitydata/chronology.py"),
    (P + "listings.base", "listings/base.py"),
    (P + "listings.samples", "listings/samples.py"),
    (P + "listings.worksheets", "listings/worksheets.py"),
    (P + "listings.reports", "listings/reports.py"),
    (P + "listings.instruments", "listings/instruments.py"),
    (P + "dashboard.results", "dashboard/results.py"),
    (P + "dashboard.operators", "dashboard/operators.py"),
    (P + "dashboard.filters", "dashboard/filters.py"),
    (P + "dashboard.columns", "dashboard/columns.py"),
    (P + "coa.filename", "coa/filename.py"),
    (P + "catalog", "catalog.py"),
    (P + "defaults", "defaults.py"),
]

# (fichier de test, classes qui n'ont pas besoin d'un site Plone)
PURE_CASES = [
    ("test_security_scientific_scope.py", None),
    ("test_security_provenance.py", ["TestScientificProvenance"]),
    ("test_security_technical.py", ["TestTechnicalVerification"]),
    ("test_security_snapshot.py", None),
    ("test_security_ledger.py", None),
    ("test_security_lifecycle.py", None),
    ("test_security_fingerprint.py", None),
    ("test_security_approval.py", None),
    ("test_security_contributors.py", None),
    ("test_security_scope.py", None),
    ("test_security_native.py", None),
    ("test_security_guards.py", None),
    ("test_security_permissions.py", None),
    ("test_access_policy.py", None),
    ("test_vocabularies.py",
     ["TestTemperatureVocabulary", "TestCodeArticleVocabulary"]),
    ("test_indexers.py", ["TestIndexStringNormalisation",
                          "TestIndexDateNormalisation",
                          "TestContactTitleResolution",
                          "TestReferenceUid"]),
    ("test_schema.py", ["TestExtenderDeclaration", "TestNativeRequiredFields"]),
    ("test_qualitydata.py", ["TestQualityDataDeclaration",
                             "TestVocabularyPlaceholders"]),
    ("test_listings.py", None),   # tout le fichier est pur
    ("test_dashboard.py", None),  # idem
    ("test_dashboard_operators.py", None),
    ("test_dashboard_sorting.py", None),
    ("test_dashboard_filters.py", None),
    ("test_coa_filename.py", None),
    ("test_export_names.py", None),
    ("test_catalog_wiring.py", None),
    ("test_field_references.py", None),
    ("test_defaults.py", None),
    ("test_repetitions.py", None),
    ("test_worksheet_precision.py", None),
    ("test_worksheet_quality.py", None),
    ("test_metrology.py", None),
    ("test_reminders.py", None),
    ("test_notifications.py", None),
    ("test_notification_queue.py", None),
    ("test_notification_transport.py", None),
    ("test_notification_policy.py", None),
    ("test_notification_config.py", None),
    ("test_audit.py", None),
    ("test_corrective.py", None),
    ("test_inventory.py", None),
    ("test_csv_preview.py", None),
    ("test_coa_validation.py", None),
    ("test_coa_publication.py", None),
    ("test_coa_ratios.py", None),
    ("test_coa_precision_pure.py", None),
    ("test_coa_preview_route.py", None),
    ("test_journal_display.py", None),
    ("test_coa_language.py", None),
    ("test_coa_laboratory.py", None),
    ("test_datetime_policy.py", None),
    ("test_sample_search.py", None),
    ("test_report_search.py", None),
    ("test_quality_presentation.py", None),
    ("test_extraction_chronology.py", None),
    ("test_i18n.py", None),
    ("test_sample_result_precision.py", None),
    ("test_sample_decimal.py", None),
]


def load_test_module(filename):
    path = os.path.join(ROOT, "tests", filename)
    name = "trimeta_" + filename[:-3]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    install_stubs()
    install_package_shims()

    for dotted, relpath in MODULES:
        load(dotted, relpath)

    # suggestions.py a besoin de BTrees, absent hors Zope. Seule la
    # constante SUGGESTION_FIELDS est lue par les tests: on
    # l'extrait du source plutot que d'importer le module.
    import re
    src = open(os.path.join(ROOT, "suggestions.py"),
               encoding="utf-8").read()
    block = re.search(r"SUGGESTION_FIELDS = \((.*?)\)", src, re.S).group(1)
    # Les lignes de commentaire d'abord: le bloc en contient, et une
    # chaine citee dans un commentaire ("rajout memorise") se
    # retrouverait sinon dans la liste des champs.
    block = "\n".join(line for line in block.splitlines()
                      if not line.lstrip().startswith("#"))
    fields = tuple(re.findall(r'"([^"]+)"', block))
    make_module(P + "suggestions", SUGGESTION_FIELDS=fields)

    # schema_modifier: idem, seule HIDDEN_NATIVE_FIELDS est lue.
    load(P + "schema_modifier", "schema_modifier.py")

    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for filename, classnames in PURE_CASES:
        module = load_test_module(filename)
        if classnames is None:
            suite.addTest(module.test_suite())
            continue
        for classname in classnames:
            suite.addTest(
                loader.loadTestsFromTestCase(getattr(module, classname)))

    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
