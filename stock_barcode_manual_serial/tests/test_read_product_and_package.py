# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import ManualSerialBarcodeCommon


@tagged('post_install', '-at_install')
class TestReadProductAndPackage(ManualSerialBarcodeCommon):

    def test_read_product_and_package_without_location(self):
        product = self._create_serial_product()
        lot = self._add_serial_stock(product, self.stock_loc)
        res = product.read_product_and_package(lot_ids=[lot.id])
        self.assertIn('quant', res)
        self.assertFalse(res['quant'].get('package_id'))

    def test_read_product_and_package_scoped_to_source_location(self):
        product = self._create_serial_product()
        branch = self.env['stock.location'].create({
            'name': self._unique_name('TEST-BRANCH'),
            'location_id': self.stock_loc.id,
            'usage': 'internal',
        })
        lot_at_main = self._add_serial_stock(product, self.stock_loc)
        package = self.env['stock.quant.package'].create({
            'name': self._unique_name('TEST-PKG'),
        })
        self._add_serial_stock(
            product, branch, self._unique_name('TEST-SN-BRN'), package=package,
        )
        res_main = product.read_product_and_package(
            lot_ids=[lot_at_main.id], location_id=self.stock_loc.id,
        )
        self.assertIn('quant', res_main)
        self.assertFalse(res_main['quant'].get('package_id'))

        lot_at_branch = self._add_serial_stock(
            product, branch, self._unique_name('TEST-SN-BRN'), package=package,
        )
        res_branch = product.read_product_and_package(
            lot_ids=[lot_at_branch.id], location_id=branch.id,
        )
        self.assertIn('quant', res_branch)
        self.assertTrue(res_branch['quant'].get('package_id'))
