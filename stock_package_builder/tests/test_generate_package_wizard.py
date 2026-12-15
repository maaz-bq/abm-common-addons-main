# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import PackageBuilderCommon


@tagged('post_install', '-at_install')
class TestGeneratePackageWizard(PackageBuilderCommon):

    def test_generate_package_wizard_creates_packages(self):
        """E11: wizard bulk-creates empty packages with build_location_id."""
        product = self._create_serial_product()
        Wizard = self.env['stock.generate.package.wizard']
        before = self.Package.search_count([])
        wizard = Wizard.create({
            'quantity': 5,
            'location_id': self.stock_loc.id,
            'product_id': product.id,
        })
        action = wizard.action_generate()
        self.assertEqual(action['res_model'], 'stock.quant.package')
        created = self.Package.search(action['domain'])
        self.assertEqual(len(created), 5)
        self.assertTrue(all(p.build_location_id == self.stock_loc for p in created))
        self.assertTrue(all(p.product_id == product for p in created))
        self.assertGreaterEqual(self.Package.search_count([]), before + 5)
