# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSaleOrderLineTax(TransactionCase):

    def setUp(self):
        super().setUp()
        self.tax = self.env['account.tax'].search([
            ('type_tax_use', '=', 'sale'),
            ('company_id', '=', self.env.company.id),
        ], limit=1)
        if not self.tax:
            self.tax = self.env['account.tax'].create({
                'name': 'VAT test 15%',
                'amount': 15,
                'type_tax_use': 'sale',
                'company_id': self.env.company.id,
            })
        self.other_tax = self.env['account.tax'].search([
            ('type_tax_use', '=', 'sale'),
            ('company_id', '=', self.env.company.id),
            ('id', '!=', self.tax.id),
        ], limit=1)
        if not self.other_tax:
            self.other_tax = self.env['account.tax'].create({
                'name': 'VAT test 5%',
                'amount': 5,
                'type_tax_use': 'sale',
                'company_id': self.env.company.id,
            })
        self.product = self.env['product.product'].search([
            ('sale_ok', '=', True),
            ('taxes_id', '!=', False),
        ], limit=1)
        if not self.product:
            self.skipTest('Need a sale product with customer taxes configured.')
        self.other_product = self.env['product.product'].search([
            ('sale_ok', '=', True),
            ('id', '!=', self.product.id),
        ], limit=1)
        if not self.other_product:
            self.skipTest('Need a second sale product.')
        self.partner = self.env['sale.order'].search([], limit=1).partner_id
        if not self.partner:
            self.skipTest('Need a sale order with customer.')

    def test_create_line_does_not_copy_product_taxes(self):
        self.assertTrue(self.product.taxes_id)
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
        })
        line = self.env['sale.order.line'].create({
            'order_id': order.id,
            'product_id': self.product.id,
            'product_uom_qty': 1,
        })
        self.assertFalse(line.tax_id)

    def test_write_product_preserves_manual_line_tax(self):
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
        })
        line = self.env['sale.order.line'].create({
            'order_id': order.id,
            'product_id': self.product.id,
            'product_uom_qty': 1,
            'tax_id': [(6, 0, [self.other_tax.id])],
        })
        line.write({'product_id': self.other_product.id})
        self.assertEqual(line.tax_id, self.other_tax)
