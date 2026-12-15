# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ManualSerialBarcodeCommon


@tagged('post_install', '-at_install')
class TestSerialAtSourceLocation(ManualSerialBarcodeCommon):

    def _create_internal_picking(self, product, qty=1, location=None):
        location = location or self.stock_loc
        dest = self.env['stock.location'].create({
            'name': self._unique_name('TEST-DEST'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        ptype = self.wh.int_type_id
        picking = self.Picking.create({
            'picking_type_id': ptype.id,
            'location_id': location.id,
            'location_dest_id': dest.id,
            'origin': self._unique_name('TEST-INT'),
        })
        self.Move.create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': qty,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': ptype.id,
            'location_id': location.id,
            'location_dest_id': dest.id,
        })
        picking.action_confirm()
        picking.action_assign()
        picking._reconcile_manual_scan_placeholder_lines()
        return picking

    def test_reject_serial_not_at_source_location(self):
        product = self._create_serial_product()
        other = self.env['stock.location'].create({
            'name': self._unique_name('TEST-OTHER'),
            'location_id': self.stock_loc.location_id.id,
            'usage': 'internal',
        })
        lot_elsewhere = self._add_serial_stock(
            product, other, self._unique_name('TEST-SN-ELSE'),
        )
        picking = self._create_internal_picking(product, qty=1)
        line = self._first_serial_line(picking)

        with self.assertRaises(UserError) as err:
            line.write({
                'lot_id': lot_elsewhere.id,
                'lot_name': lot_elsewhere.name,
                'qty_done': 1,
            })
        self.assertIn('not available in this location', str(err.exception))
        self.assertFalse(line.lot_id)

    def test_accept_serial_at_source_location(self):
        product = self._create_serial_product()
        lot = self._add_serial_stock(
            product, self.stock_loc, self._unique_name('TEST-SN-OK'),
        )
        picking = self._create_internal_picking(product, qty=1)
        line = self._first_serial_line(picking)

        line.write({
            'lot_id': lot.id,
            'lot_name': lot.name,
            'qty_done': 1,
        })
        self.assertEqual(line.lot_id, lot)
        self.assertEqual(line.qty_done, 1)

    def test_accept_serial_in_child_of_source_location(self):
        product = self._create_serial_product()
        shelf = self.env['stock.location'].create({
            'name': self._unique_name('TEST-SHELF'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        lot = self._add_serial_stock(
            product, shelf, self._unique_name('TEST-SN-CHILD'),
        )
        picking = self._create_internal_picking(product, qty=1)
        line = self._first_serial_line(picking)

        line.write({
            'lot_id': lot.id,
            'lot_name': lot.name,
            'qty_done': 1,
        })
        self.assertEqual(line.lot_id, lot)
