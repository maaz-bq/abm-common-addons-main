# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import PackageBuilderCommon


@tagged('post_install', '-at_install')
class TestPackageBuilder(PackageBuilderCommon):

    def test_add_serial_to_package_at_build_location(self):
        product = self._create_serial_product()
        lot = self._add_loose_serial(product, self.stock_loc)
        package = self._create_package(self.stock_loc, product)
        result = package._add_serial_by_barcode(lot.name)
        self.assertEqual(result, lot.name)
        quant = self.Quant.search([
            ('lot_id', '=', lot.id),
            ('package_id', '=', package.id),
        ], limit=1)
        self.assertTrue(quant)
        self.assertEqual(quant.quantity, 1.0)

    def test_reject_serial_already_in_another_package(self):
        """E8: serial cannot be added to a second package."""
        product = self._create_serial_product()
        lot = self._add_loose_serial(product, self.stock_loc)
        pack_a = self._create_package(self.stock_loc, product)
        pack_b = self._create_package(self.stock_loc, product)
        pack_a._add_serial_by_barcode(lot.name)
        with self.assertRaises(UserError) as err:
            pack_b._add_serial_by_barcode(lot.name)
        self.assertIn('already in package', str(err.exception))

    def test_reject_serial_not_at_build_location(self):
        """E9: serial must be available at the package packing location."""
        product = self._create_serial_product()
        lot = self._add_loose_serial(product, self.stock_loc)
        package = self._create_package(self.branch_loc, product)
        with self.assertRaises(UserError) as err:
            package._add_serial_by_barcode(lot.name)
        self.assertIn('not available', str(err.exception).lower())

    def test_reject_reserved_serial(self):
        """E10: fully reserved serial cannot be packed."""
        product = self._create_serial_product()
        lot = self._add_loose_serial(product, self.stock_loc)
        dest = self.env['stock.location'].create({
            'name': self._unique_name('TEST-RESV-DEST'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
            'origin': self._unique_name('TEST-RESV'),
        })
        self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 1,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': self.wh.int_type_id.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': dest.id,
        })
        picking.action_confirm()
        picking.action_assign()
        quant = self.Quant.search([
            ('lot_id', '=', lot.id),
            ('location_id', '=', self.stock_loc.id),
        ], limit=1)
        if quant.reserved_quantity < 1:
            self.skipTest('Serial could not be reserved in this database')
        package = self._create_package(self.stock_loc, product)
        with self.assertRaises(UserError) as err:
            package._add_serial_by_barcode(lot.name)
        self.assertIn('reserved', str(err.exception).lower())

    def test_remove_serial_from_package(self):
        """E12 (partial): individual serial can be removed from a package."""
        product = self._create_serial_product()
        lot = self._add_loose_serial(product, self.stock_loc)
        package = self._create_package(self.stock_loc, product)
        package._add_serial_by_barcode(lot.name)
        quant = self.Quant.search([
            ('lot_id', '=', lot.id),
            ('package_id', '=', package.id),
        ], limit=1)
        package._remove_serial_quant(quant)
        self.assertFalse(quant.package_id)

    def test_unpack_all_clears_package(self):
        """E12: unpack all removes every serial from the package."""
        product = self._create_serial_product()
        lots = [
            self._add_loose_serial(product, self.stock_loc),
            self._add_loose_serial(product, self.stock_loc),
        ]
        package = self._create_package(self.stock_loc, product)
        for lot in lots:
            package._add_serial_by_barcode(lot.name)
        package.unpack()
        packed = self.Quant.search([
            ('package_id', '=', package.id),
            ('quantity', '>', 0),
        ])
        self.assertFalse(packed)

    def test_reject_wrong_product_serial_on_scan(self):
        product_a = self._create_serial_product()
        product_b = self._create_serial_product()
        lot_b = self._add_loose_serial(product_b, self.stock_loc)
        package = self._create_package(self.stock_loc, product=product_a)
        with self.assertRaises(UserError) as err:
            package._add_serial_by_barcode(lot_b.name)
        self.assertIn('only', str(err.exception).lower())

    def test_product_locked_after_package_has_content(self):
        product = self._create_serial_product()
        other = self._create_serial_product()
        lot = self._add_loose_serial(product, self.stock_loc)
        package = self._create_package(self.stock_loc, product=product)
        package._add_serial_by_barcode(lot.name)
        with self.assertRaises(UserError) as err:
            package.write({'product_id': other.id})
        self.assertIn('cannot be changed', str(err.exception).lower())

    def test_quant_write_rejects_wrong_product_for_typed_package(self):
        product_a = self._create_serial_product()
        product_b = self._create_serial_product()
        lot_b = self._add_loose_serial(product_b, self.stock_loc)
        package = self._create_package(self.stock_loc, product=product_a)
        quant = self.Quant.search([
            ('lot_id', '=', lot_b.id),
            ('location_id', '=', self.stock_loc.id),
        ], limit=1)
        with self.assertRaises(UserError):
            quant.write({'package_id': package.id})
