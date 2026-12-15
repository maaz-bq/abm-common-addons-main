# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ManualSerialBarcodeCommon


@tagged('post_install', '-at_install')
class TestPartialPackageScan(ManualSerialBarcodeCommon):

    def _create_package_with_serials(self, product, location, prefix, count=3):
        package = self.env['stock.quant.package'].create({
            'name': self._unique_name('TEST-PKG'),
            'build_location_id': location.id,
            'product_id': product.id,
        })
        lots = []
        for i in range(1, count + 1):
            lot_name = '%s-%03d' % (prefix, i)
            lots.append(self._add_serial_stock(
                product, location, lot_name, package=package,
            ))
        return package, lots

    def _fill_line_from_package(self, picking, lot, package):
        line = picking._get_manual_barcode_move_lines().filtered(
            lambda ml: not ml.lot_id and not ml.lot_name
        )[:1]
        self.assertTrue(line, 'Expected an empty scan line')
        line.write({
            'lot_id': lot.id,
            'lot_name': lot.name,
            'qty_done': 1,
            'package_id': package.id,
            'result_package_id': package.id,
        })
        return line

    def test_validate_rejects_partial_package_scan(self):
        product = self._create_serial_product()
        package, lots = self._create_package_with_serials(
            product, self.stock_loc, self._unique_name('TEST-SN'), count=3,
        )
        dest = self.env['stock.location'].create({
            'name': self._unique_name('TEST-DEST'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
            'origin': self._unique_name('TEST-PKG-VAL'),
        })
        self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 3,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
        })
        picking.action_confirm()
        picking._prepare_manual_barcode_scan()
        for lot in lots[:2]:
            self._fill_line_from_package(picking, lot, package)
        with self.assertRaises(UserError) as err:
            picking.button_validate()
        self.assertIn('Partial package picks are not allowed', str(err.exception))
        self.assertIn(package.name, str(err.exception))

    def test_clear_scan_line_clears_all_package_serials(self):
        product = self._create_serial_product()
        package, lots = self._create_package_with_serials(
            product, self.stock_loc, self._unique_name('TEST-SN'), count=3,
        )
        dest = self.env['stock.location'].create({
            'name': self._unique_name('TEST-DEST'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
            'origin': self._unique_name('TEST-PKG-CLR'),
        })
        self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 3,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
        })
        picking.action_confirm()
        picking._prepare_manual_barcode_scan()
        lines = []
        for lot in lots:
            lines.append(self._fill_line_from_package(picking, lot, package))
        picking.barcode_clear_scan_line(lines[0].id)
        filled = picking._get_manual_barcode_move_lines().filtered(
            lambda ml: ml.lot_id or ml.lot_name
        )
        self.assertFalse(
            filled,
            'Trashing one package serial should clear every serial from that package',
        )
        self.assertFalse(picking.manual_barcode_package_id)

    def test_validate_allowed_after_trash_one_from_package_scan(self):
        product = self._create_serial_product()
        package, lots = self._create_package_with_serials(
            product, self.stock_loc, self._unique_name('TEST-SN'), count=3,
        )
        dest = self.env['stock.location'].create({
            'name': self._unique_name('TEST-DEST'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
            'origin': self._unique_name('TEST-PKG-TRASH'),
        })
        self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 3,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
        })
        picking.action_confirm()
        picking._prepare_manual_barcode_scan()
        lines = []
        for lot in lots:
            lines.append(self._fill_line_from_package(picking, lot, package))
        picking.barcode_clear_scan_line(lines[0].id)
        picking._check_partial_package_scans_raise()

    def test_validate_allowed_after_all_package_scans_cleared(self):
        product = self._create_serial_product()
        package, lots = self._create_package_with_serials(
            product, self.stock_loc, self._unique_name('TEST-SN'), count=3,
        )
        dest = self.env['stock.location'].create({
            'name': self._unique_name('TEST-DEST'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
            'origin': self._unique_name('TEST-PKG-OK'),
        })
        self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 3,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
        })
        picking.action_confirm()
        picking._prepare_manual_barcode_scan()
        lines = []
        for lot in lots:
            lines.append(self._fill_line_from_package(picking, lot, package))
        for line in lines:
            picking.barcode_clear_scan_line(line.id)
        self.assertFalse(picking.manual_barcode_package_id)
        picking._check_partial_package_scans_raise()

    def test_backorder_wizard_rejects_partial_package_scan(self):
        product = self._create_serial_product()
        package, lots = self._create_package_with_serials(
            product, self.stock_loc, self._unique_name('TEST-SN'), count=3,
        )
        dest = self.env['stock.location'].create({
            'name': self._unique_name('TEST-DEST'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
            'origin': self._unique_name('TEST-PKG-BO'),
        })
        self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 3,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
        })
        picking.action_confirm()
        picking._prepare_manual_barcode_scan()
        for lot in lots[:2]:
            self._fill_line_from_package(picking, lot, package)
        wiz = self.env['stock.backorder.confirmation'].create({
            'pick_ids': [(4, picking.id)],
        })
        with self.assertRaises(UserError) as err:
            wiz.process()
        self.assertIn('Partial package picks are not allowed', str(err.exception))
