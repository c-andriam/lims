# -*- coding: utf-8 -*-
from __future__ import unicode_literals
from decimal import Decimal
import unittest

from senaite.trimeta.samplefields import inventory as inv


class TestStockConsultation(unittest.TestCase):
    def test_internal_summary_requires_explicit_opt_in(self):
        for role in ('LabClerk', 'Verifier', 'Publisher'):
            roles = ['Authenticated', role]
            self.assertIsNone(inv.stock_role(roles, 'u'))
            self.assertEqual(inv.stock_role(roles, 'u', True), 'summary')
            self.assertIsNone(inv.stock_role(roles, '', True))
            self.assertIsNone(inv.stock_role([role], 'u', True))
        self.assertIsNone(inv.stock_role(['Authenticated'], 'u', True))

    def test_external_and_mixed_roles_denied(self):
        for external in ('Anonymous', 'Client', 'ClientGuest', 'RegulatoryInspector'):
            for role in ('Verifier', 'LabClerk', 'Publisher', 'Analyst', 'StockManager', 'LabManager'):
                self.assertIsNone(inv.stock_role(['Authenticated', role, external], 'u', True))

    def test_existing_stock_roles_keep_their_rights(self):
        self.assertEqual(inv.stock_role(['Authenticated', 'Verifier', 'Analyst'], 'u'), 'operate')
        self.assertEqual(inv.stock_role(['Authenticated', 'Publisher', 'StockManager'], 'u'), 'manage')

    def test_projection_and_search_exclude_private_fields(self):
        row = dict(code='QA', name='Stock', category='Liquid', kind='supply', unit='L',
                   minimum=Decimal('1'), balance=Decimal('2'), expiry='', condition='Bon',
                   supplier='PRIVATE', note='PRIVATE', lot='PRIVATE', place='PRIVATE')
        visible = inv.availability(row, '2026-12-18')
        self.assertEqual(set(visible), {'code','name','category','family','unit','balance','warning'})
        self.assertNotIn('PRIVATE', str(visible))
        self.assertTrue(set(inv.SUMMARY_SEARCH).issubset(visible))


class TestInventory(unittest.TestCase):
    def setUp(self):
        self.lists = dict(inv.DEFAULTS)
        self.places = inv.locations()
        self.data = dict(kind='supply', category='liquid', name='Test', code='test-1',
                         amount='10.5', condition='Bon', level='optional',
                         unit='L', place='Placard 1', minimum='1')

    def move(self, action, row=None, **changes):
        values = dict(self.data) if action in ('create', 'update') else {}
        values.update(changes)
        return inv.change(action, row, values, self.lists, self.places, '2026-12-15')[0]

    def test_stock_dates_and_extensible_reagent_evidence(self):
        row = self.move('create', name='Methanol', category='Solvant nouveau',
                        lot='QA-METH-01', manufactured='2026-01-01',
                        acquired='2026-02-01', expiry='2027-01-01')
        event = dict(number=1, identifier=row['code'], after=row)
        snapshot = inv.reagent_evidence(event)
        self.assertEqual(snapshot['category'], 'Solvant nouveau')
        self.assertEqual(snapshot['manufactured'], '2026-01-01')
        updated = self.move('update', row, name='Methanol', category='Solvant nouveau',
                            lot='QA-METH-02')
        self.assertEqual(updated['acquired'], row['acquired'])
        self.assertEqual(snapshot['lot'], 'QA-METH-01')
        self.assertEqual(inv.reagent_evidence(event), snapshot)
        self.assertRaises(inv.Refused, inv.reagent_evidence,
                          dict(event, after=dict(row, lot='')))
        self.assertRaises(inv.Refused, inv.reagent_evidence,
                          dict(event, after=dict(row, kind='equipment')))
        self.assertRaises(inv.Refused, self.move, 'create',
                          manufactured='2026-02-01', expiry='2026-01-01')
        self.assertRaises(inv.Refused, self.move, 'create',
                          manufactured='2026-02-01', acquired='2026-01-01')
        self.assertRaises(inv.Refused, self.move, 'create', acquired='2026-02-30')
        self.assertRaises(inv.Refused, self.move, 'create', kind='equipment',
                          category='Balance', unit='pieces', amount='1', manufactured='2026-01-01')
        legacy = dict(row)
        del legacy['acquired']
        del legacy['manufactured']
        self.assertEqual(inv.reagent_evidence(dict(event, after=legacy))['acquired'], '')
        self.assertEqual(self.move('use', legacy, amount='1')['balance'], Decimal('9.5'))


    def test_dynamic_reagent_associations(self):
        from copy import deepcopy
        row = self.move('create', name='Methanol', category='Solvant nouveau',
                        lot='QA-METH-01', manufactured='2026-01-01',
                        acquired='2026-02-01', expiry='2027-01-01')
        event = dict(number=1, identifier=row['code'], after=row)
        store = dict(items={row['code']: row}, journal={1: event})
        before = deepcopy(store)
        args = ('2026-12-15', '2026-12-17', 'qa_analyst', '2026-12-17T12:00:00Z')
        history = inv.link_reagent((), store, 1, *args)
        self.assertEqual(store, before)
        self.assertEqual(inv.active_reagent_links(history)[0]['evidence']['lot'], 'QA-METH-01')
        self.assertRaises(inv.Refused, inv.link_reagent, history, store, 1, *args)
        self.assertRaises(inv.Refused, inv.link_reagent, (), store, 2, *args)
        for date in ('', '2026-01-31', '2026-12-18', '2026-02-30'):
            self.assertRaises(inv.Refused, inv.link_reagent, (), store, 1,
                              date, *args[1:])
        self.assertRaises(inv.Refused, inv.link_reagent, (), store, 1,
                          '2027-01-02', '2027-01-03', *args[2:])
        updated = self.move('update', row, name='Methanol', category='Solvant nouveau',
                            lot='QA-METH-02')
        store['items'][row['code']] = updated
        store['journal'][2] = dict(number=2, identifier=row['code'], after=updated)
        self.assertRaises(inv.Refused, inv.link_reagent, (), store, 1, *args)
        next_history = inv.link_reagent(history, store, 2, *args)
        self.assertEqual(len(inv.active_reagent_links(next_history)), 2)
        self.assertEqual(history[0]['evidence']['lot'], 'QA-METH-01')
        self.assertRaises(inv.Refused, inv.revoke_reagent, next_history, 1,
                          '', *args[2:])
        corrected = inv.revoke_reagent(next_history, 1, 'Correction du lot', *args[2:])
        self.assertEqual(len(corrected), 3)
        self.assertEqual(corrected[0], history[0])
        self.assertEqual(inv.active_reagent_links(corrected)[0]['evidence']['lot'], 'QA-METH-02')
        self.assertRaises(inv.Refused, inv.revoke_reagent, corrected, 1,
                          'Déjà annulé', *args[2:])
        unusable = dict(updated, condition='Non utilisable')
        store['items'][row['code']] = unusable
        store['journal'][3] = dict(number=3, identifier=row['code'], after=unusable)
        self.assertEqual(inv.current_reagent_events(store), {})
        self.assertRaises(inv.Refused, inv.link_reagent, (), store, 3, *args)

    def test_reagent_association_legacy_and_equipment(self):
        row = self.move('create', lot='QA-OLD')
        del row['manufactured']
        del row['acquired']
        equip = self.move('create', code='EQ-1', kind='equipment', category='Balance',
                          unit='pieces', amount='1', lot='SERIE-1')
        store = dict(items={row['code']: row, equip['code']: equip},
                     journal={1: dict(number=1, identifier=row['code'], after=row),
                              2: dict(number=2, identifier=equip['code'], after=equip)})
        args = ('2026-12-15', '2026-12-17', 'qa', '2026-12-17T12:00:00Z')
        history = inv.link_reagent((), store, 1, *args)
        self.assertEqual(history[0]['evidence']['acquired'], '')
        self.assertEqual(history[0]['evidence']['manufactured'], '')
        self.assertRaises(inv.Refused, inv.link_reagent, (), store, 2, *args)
        self.assertEqual(inv.current_reagent_events(None), {})

    def test_movement_labels_and_legacy_codes(self):
        for code in ('use', 'issue', 'return', 'count', 'retire', 'receive'):
            label = inv.ACTIONS[code]
            for value in (code, label, label.upper()):
                self.assertEqual(inv.movement_code(value, [(code, label)], 4), code)
        self.assertEqual(inv.movement_code(' entree ', [('receive', 'Entrée')], 4), 'receive')

    def test_movement_cannot_expand_allowed_choices(self):
        for value in ('Entrée', 'receive', 'issue', 'Retour', '', ' ', 'create', 'x'):
            self.assertRaises(inv.Refused, inv.movement_code, value, [('use', 'Consommation')], 4)

    def test_history_consumption_and_receipt(self):
        initial = self.move('create')
        initial['note'] = 'Conserver'
        used = self.move('use', initial, amount='1.8')
        history = inv.history_details(initial, used)
        self.assertEqual(history['delta'], dict(text='-2 L', style='stock-down'))
        self.assertEqual(history['fields'][-1]['final'], 'Conserver')
        self.assertFalse(any(f['changed'] for f in history['fields']))
        self.assertEqual(history['quantities'][3]['delta']['text'], '+2 L')
        received = self.move('receive', used, amount='0,5')
        self.assertEqual(inv.history_details(used, received)['delta'],
                         dict(text='+0,5 L', style='stock-up'))

    def test_history_creation_edit_and_missing_values(self):
        row = self.move('create')
        self.assertEqual(inv.history_details(None, row)['delta']['text'], '—')
        new = dict(row, minimum=Decimal('0'), supplier='Nouveau', note='A')
        data = inv.history_details(row, new)
        self.assertEqual(data['delta']['text'], '0 L')
        self.assertEqual(data['quantities'][-1]['delta']['text'], '-1 L')
        self.assertEqual([f['label'] for f in data['fields'] if f['changed']],
                         ['Fournisseur', 'Observation de la fiche'])
        self.assertEqual(inv.history_details(row, dict(row, unit='kg'))['delta']['text'], '—')
        self.assertFalse(inv.history_details(self.places['placard 1'], None)['quantities'])

    def test_history_equipment_issued_returned(self):
        row = self.move('create', kind='equipment', category='Pipette', amount='2', unit='pieces')
        issued = self.move('issue', row, amount='1')
        returned = self.move('return', issued, amount='1')
        self.assertEqual(inv.history_details(row, issued)['delta']['style'], 'stock-down')
        data = inv.history_details(issued, returned)
        self.assertEqual(data['delta']['style'], 'stock-up')
        self.assertEqual(data['quantities'][3]['delta']['style'], 'stock-down')
        self.assertEqual(data['quantities'][3]['label'], 'En service')

    def test_instrument_link_unique_and_no_retroactive_history(self):
        uid = 'a' * 32
        row = self.move('create', kind='equipment', category='Balance', amount='1', unit='pieces')
        linked = inv.link_instrument(row, {}, uid)
        self.assertNotIn('instrument_uid', row)
        self.assertFalse(inv.instrument_event({'after': row}, uid))
        self.assertTrue(inv.instrument_event({'after': linked}, uid))
        self.assertFalse(inv.instrument_event({'after': linked}, 'b' * 32))
        self.assertRaises(inv.Refused, inv.link_instrument, linked, {}, 'b' * 32)
        other = dict(row, code='OTHER')
        self.assertRaises(inv.Refused, inv.link_instrument, other, {row['code']: linked}, uid)
        self.assertRaises(inv.Refused, inv.link_instrument, dict(row, balance=Decimal(2)), {}, uid)
        self.assertRaises(inv.Refused, inv.link_instrument, self.move('create'), {}, uid)
        self.assertRaises(inv.Refused, self.move, 'receive', linked, amount='1')
        self.assertRaises(inv.Refused, self.move, 'count', linked, amount='2')
        issued = self.move('issue', linked, amount='1')
        self.assertEqual(issued['instrument_uid'], uid)
        self.assertEqual(self.move('return', issued, amount='1')['instrument_uid'], uid)

    def test_litre(self):
        for text, expected in [('1.2', '1'), ('1,5', '1.5'), ('1,8', '2'),
                               ('1.249999', '1'), ('1.25', '1.5'), ('1,75', '2'),
                               ('0.25', '0.5'), ('0', '0'), ('9.999999', '10')]:
            self.assertEqual(inv.quantity(text, 'L'), Decimal(expected))

    def test_reject_invalid(self):
        for text in ['0.1', '-1', 'nan', 'inf', '1e5', '0,25,3', '1.0000001',
                     '999999999999.999999', '', '1 000', '=1+1']:
            self.assertRaises(inv.Refused, inv.quantity, text, 'L')

    def test_whole_and_custom(self):
        self.assertRaises(inv.Refused, inv.quantity, '2.3', 'Pièce(s)')
        self.assertEqual(inv.quantity('0.000001', 'kg'), Decimal('0.000001'))

    def test_suggestions(self):
        self.assertFalse(self.lists['equipment'])
        for name in ('Pipétte', '  PIPETTE ', 'pipétte'):
            inv.choice(self.lists, 'equipment', name)
        self.assertEqual(self.lists['equipment'], ('Pipétte',))
        self.assertEqual(inv.choice(self.lists, 'unit', 'Litres'), 'L')
        self.assertEqual(inv.choice(self.lists, 'supply', 'liquid'), 'Liquide')

    def test_available(self):
        initial = self.move('create')
        row = self.move('receive', initial, amount='1,8')
        self.assertEqual(row['balance'], Decimal('12.5'))
        row = self.move('use', row, amount='1.2')
        self.assertEqual(row['balance'], Decimal('11.5'))
        row = self.move('count', row, amount='8.5')
        self.assertEqual(row['adjusted'], -3)
        row = self.move('retire', row, amount='1.5')
        self.assertEqual(row['balance'], 7)
        self.assertEqual(initial['balance'], Decimal('10.5'))

    def test_negative(self):
        initial = self.move('create', amount='1.5')
        self.assertRaises(inv.Refused, self.move, 'use', initial, amount='1.8')
        self.assertRaises(inv.Refused, self.move, 'use', initial, amount='0')
        self.assertRaises(inv.Refused, self.move, 'return', initial, amount='1')

    def test_equipment_identity_and_historical_compatibility(self):
        del self.lists['test_function']
        self.data.update(kind='equipment', category='Balance', unit='Pièce(s)', amount='1')
        row = self.move('create')
        self.assertNotIn('test_status', row)
        changed = self.move('update', row, brand='A', reference='REF-2', specifics='0,1 g',
                            test_function='pesage', test_status='Acceptable')
        self.assertEqual(changed['test_function'], 'Pesage')
        self.assertEqual(changed['condition'], 'Bon')
        self.assertEqual(len([x for x in inv.history_details(row, changed)['fields']
                              if x['changed']]), 5)
        other = self.move('update', changed, test_function='Viscosité')
        self.assertEqual(other['test_status'], 'Acceptable')
        self.assertIn('Viscosité', self.lists['test_function'])
        self.assertEqual(self.move('issue', other, amount='1')['reference'], 'REF-2')
        self.assertNotIn('brand', row)

    def test_equipment_status_independent_blocks(self):
        self.assertRaises(inv.Refused, self.move, 'create', test_status='OK')
        self.data.update(kind='equipment', category='Balance', unit='Pièce(s)', amount='1')
        row = self.move('create', test_status='NOK')
        self.assertRaises(inv.Refused, self.move, 'issue', row, amount='1')
        for invalid in ('', 'Bon', ['OK']):
            self.assertRaises(inv.Refused, self.move, 'update', row, test_status=invalid)
        broken = self.move('update', row, test_status='OK', condition='Non utilisable')
        self.assertRaises(inv.Refused, self.move, 'issue', broken, amount='1')
        self.assertEqual(row['test_status'], 'NOK')

    def test_equipment(self):
        row = self.move('create', kind='equipment', category='Pipette', amount='2', unit='pieces')
        self.assertRaises(inv.Refused, self.move, 'use', row, amount='1')
        row = self.move('issue', row, amount='1')
        self.assertEqual(row['issued'], 1)
        self.assertRaises(inv.Refused, self.move, 'return', row, amount='2')
        self.assertEqual(self.move('return', row, amount='1')['balance'], 2)

    def test_lock_and_alert(self):
        row = self.move('create', amount='1', expiry='2026-12-14')
        self.assertIn('Stock bas', inv.alert(row, '2026-12-15'))
        self.assertRaises(inv.Refused, self.move, 'use', row, amount='1')
        self.assertRaises(inv.Refused, self.move, 'update', row, unit='kg')
        self.assertRaises(inv.Refused, self.move, 'create', row)

    def test_status(self):
        row = self.move('create', condition='non utilisable')
        self.assertRaises(inv.Refused, self.move, 'use', row, amount='1')
        self.assertRaises(inv.Refused, self.move, 'create', expiry='2026-02-29')
        self.assertRaises(inv.Refused, self.move, 'create', level='unknown')

    def test_locations(self):
        self.assertEqual(len(self.places), 14)
        row = self.move('create')
        self.assertRaises(inv.Refused, inv.place_change, 'remove', self.data,
                          self.places, {'x': row}, self.lists, '')
        self.assertRaises(inv.Refused, self.move, 'create', place='inconnu')


def test_suite():
    return unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(case)
                              for case in (TestInventory, TestStockConsultation))
