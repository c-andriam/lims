# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import json
import os
import sys
import unittest
from xml.etree import ElementTree
try:
    from unittest.mock import Mock, patch
except ImportError:
    from mock import Mock, patch

from senaite.trimeta.samplefields.browser import journal_display as display


class TestJournal(unittest.TestCase):
    def setUp(self):
        self.db = {}
        self.api = api = Mock()
        self.uid = 'a' * 32
        self.sample = sample = Mock()
        sample.getId.return_value = 'TVG-0001'
        sample.absolute_url.return_value = 'https://lims/clients/c1/TVG-0001'
        sample.getClient.return_value.Title.return_value = 'Recette Alpha'
        self.report = report = Mock()
        report._trimeta_generation = ('en', 3)
        api.get_object_by_uid.return_value = report
        api.get_parent.return_value = sample
        api.get_portal_type.side_effect = lambda obj: 'ARReport' if obj is report else 'AnalysisRequest'
        api.get_user.return_value.getProperty.return_value = 'Fara Publication Labo'
        self.manager = manager = Mock()
        manager.getUser.return_value.getRolesInContext.return_value = ['Manager']
        manager.getUser.return_value.getId.return_value = 'fara'
        manager.checkPermission.return_value = True
        api.get_portal.return_value.absolute_url.return_value = 'https://lims'
        modules = {
            'Products.Five.browser.pagetemplatefile': Mock(ViewPageTemplateFile=lambda p: None),
            'Products.Five.browser': Mock(BrowserView=object),
            'AccessControl': Mock(getSecurityManager=lambda: manager, Unauthorized=RuntimeError),
            'transaction': Mock(), 'Acquisition': Mock(aq_base=lambda obj: obj),
            'ZODB.POSException': Mock(ConflictError=ArithmeticError),
            'BTrees.OOBTree': Mock(OOBTree=dict), 'bika.lims': Mock(api=api),
            'zope.annotation.interfaces': Mock(IAnnotations=lambda obj: self.db),
            'plone.protect': Mock(),
            'senaite.trimeta.samplefields.coa.filename': Mock(get_sample_code=lambda s: 'QA26-2612-001')}
        modules['transaction'].get.return_value = type(str('Tx'), (object,), {})()
        scope = patch.dict(sys.modules, modules)
        scope.start()
        self.addCleanup(scope.stop)
        import runpy
        path = os.path.join(os.path.dirname(__file__), '..', 'browser', 'excel_log.py')
        self.log = runpy.run_path(path, run_name='senaite.trimeta.samplefields.browser.test_log')
        self.events = self.db[self.log['LOG']] = {}
        self.view = self.log['Journal']()
        self.view.context = api.get_portal()
        self.view.request = Mock()
        self.view.request.get.return_value = 'GET'
        self.view.template = lambda: self.view.rows

    def add(self, stamp='2026-12-21T08:14:35', **kw):
        item = dict(date=stamp, actor='fara', kind='ARReport', action='Création',
                    target=self.uid, source='SENAITE', before='{}', reason='',
                    after=json.dumps(dict(path='/clients/c1/TVG-0001/r1')))
        item.update(kw)
        self.events[stamp] = item
        return item

    def rows(self, **kw):
        self.view.request.form = kw
        return self.view()

    def test_old_record_is_enriched_without_writing(self):
        item = self.add()
        original = dict(item)
        for query in ('TVG-0001', 'QA26-2612-001', 'Recette Alpha', 'EN-3',
                      'regeneration', 'Fara Publication', self.uid):
            row, = self.rows(q=query)
            self.assertEqual(row['summary'], 'EN-3 · Anglais')
            self.assertEqual(row['stamp'], '21/12/2026 11:14:35')
            self.assertEqual(row['link'], self.sample.absolute_url())
            self.assertEqual(row['ref'], 'TVG-0001')
            self.assertEqual(row['operation_id'], '')
        self.assertEqual(item, original)

    def test_certificate_details_are_specific_to_generation(self):
        self.add()
        self.report._trimeta_generation = ('fr', 1)
        row, = self.rows()
        info = dict((f['label'], f['value']) for f in row['certificate'])
        self.assertEqual(info, {'Référence du rapport': 'QA26-2612-001',
            'Échantillon': 'TVG-0001', 'Client': 'Recette Alpha', 'Édition': 'FR-1',
            'Langue': 'Français', 'Généré par': 'Fara Publication Labo',
            'Génération (UTC+3)': '21/12/2026 11:14:35'})
        self.assertEqual(display.certificate_details(
            dict(kind='ARReport', action='Modification'), {}, 'fara'), [])
        self.assertEqual(display.certificate_details(
            dict(kind='AnalysisRequest', action='Création'), {}, 'fara'), [])

    def test_missing_report_does_not_infer_language_or_edition(self):
        self.add()
        self.api.get_object_by_uid.return_value = None
        row, = self.rows()
        info = dict((f['label'], f['value']) for f in row['certificate'])
        self.assertEqual((info['Langue'], info['Édition']), ('—', '—'))

    def test_filter_uses_local_day(self):
        self.add('2026-12-31T20:59:59.999')
        self.add('2026-12-31T21:00:00.011')
        row, = self.rows(start='2027-01-01', end='2027-01-01')
        self.assertEqual(row['stamp'], '01/01/2027 00:00:00')
        self.assertEqual(display.local_date('2026-12-21T08:15:10Z'), '21/12/2026 11:15:10')
        self.assertEqual(display.local_date(''), '—')

    def test_denied_and_missing_fallback(self):
        self.add()
        self.manager.checkPermission.return_value = False
        self.api.get_user.return_value = None
        row, = self.rows()
        self.assertEqual((row['link'], row['edition'], row['actor']), ('', '', 'fara'))
        self.assertFalse(self.api.get_parent.called)
        self.api.get_object_by_uid.return_value = None
        self.assertEqual(self.rows()[0]['ref'], 'TVG-0001')
        self.manager.getUser.return_value.getRolesInContext.return_value = ['Client', 'Manager']
        self.assertRaises(RuntimeError, self.rows)

    def test_transition_and_numeric_result(self):
        self.add(kind='AnalysisRequest', target='TVG-0001', action='Changement d’état · publish',
                 before='{"state":"verified"}', after='{"state":"published"}')
        row, = self.rows(q='publication')
        self.assertEqual(row['action'], 'Publication')
        self.assertEqual(row['summary'], 'État · Vérifié → Publié')
        delta = display.changes({'Result': 0}, {'Result': '1.75'}, {})
        self.assertEqual(display.summary(delta, ''), 'Résultat · 0 → 1,75')

    def test_technical_and_archived_rows_remain_available(self):
        self.add(action='Modification', after='{}')
        self.assertEqual(self.rows(), [])
        self.assertEqual(len(self.rows(technical='1')), 1)
        self.db[self.log['REMOVED']] = dict.fromkeys(self.events, True)
        self.assertEqual(self.rows(technical='1'), [])
        row, = self.rows(archives='1')
        self.assertTrue(row['archived'])
        self.assertFalse(row['removable'])

    def test_new_trace_correlation_and_pagination(self):
        for n in range(31):
            self.log['record']('stock', 'A', 'Entrée', {}, {'balance': n})
        self.assertEqual(len(set(i['operation_id'] for i in self.events.values())), 1)
        self.assertEqual(len(self.rows()), 30)
        self.assertTrue(self.view.more)
        self.assertEqual(len(self.rows(page='2')), 1)

    def test_all_journal_templates(self):
        for name in ('operations','audit','corrective','inventory','equipment_timeline',
                     'notification_config','reagent_links'):
            path = os.path.join(os.path.dirname(__file__), '..', 'browser', 'templates', name+'.pt')
            root = ElementTree.parse(path)
            for node in root.iter():
                for key, value in node.attrib.items():
                    if value.startswith('python:'):
                        compile(value[7:], path, 'eval')


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestJournal)
