# -*- coding: utf-8 -*-
from __future__ import unicode_literals
from decimal import Decimal
import unittest

from senaite.trimeta.samplefields import inventory as inv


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

    def test_movement_labels_and_legacy_codes(self):
        for code in ('use', 'issue', 'return', 'count', 'retire', 'receive'):
            label = inv.ACTIONS[code]
            for value in (code, label, label.upper()):
                self.assertEqual(inv.movement_code(value, [(code, label)], 4), code)
        self.assertEqual(inv.movement_code(' entree ', [('receive', 'Entrée')], 4), 'receive')

    def test_movement_cannot_expand_allowed_choices(self):
        for value in ('Entrée', 'receive', 'issue', 'Retour', '', ' ', 'create', 'x'):
            self.assertRaises(inv.Refused, inv.movement_code, value, [('use', 'Consommation')], 4)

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
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestInventory)
