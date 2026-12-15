# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ManualSerialBarcodeCommon


@tagged('post_install', '-at_install')
class TestManualReceiptValidation(ManualSerialBarcodeCommon):

    def test_receipt_rejects_existing_serial(self):
        """E14: existing lot name cannot be scanned on manual receipt."""
        product = self._create_serial_product()
        existing_name = self._unique_name('TEST-EXIST')
        self._add_serial_stock(product, self.stock_loc, existing_name)
        picking = self._create_incoming_picking(product, qty=1)
        line = self._first_serial_line(picking)
        with self.assertRaises(UserError) as err:
            line.write({'lot_name': existing_name})
        self.assertIn('already exists', str(err.exception))

    def test_receipt_rejects_package_barcode_as_serial(self):
        """E15: package reference cannot be used as a serial label on receipt."""
        product = self._create_serial_product()
        package_name = self._unique_name('TEST-PACK')
        self.env['stock.quant.package'].create({'name': package_name})
        picking = self._create_incoming_picking(product, qty=1)
        line = self._first_serial_line(picking)
        with self.assertRaises(UserError) as err:
            line.write({'lot_name': package_name})
        self.assertIn('Package', str(err.exception))
        self.assertIn('already exists', str(err.exception))

    def test_receipt_accepts_new_serial_label(self):
        """E13: new serial label is accepted on manual receipt."""
        product = self._create_serial_product()
        picking = self._create_incoming_picking(product, qty=1)
        line = self._first_serial_line(picking)
        new_name = self._unique_name('TEST-NEW')
        line.write({'lot_name': new_name})
        self.assertEqual(line.lot_name, new_name)
