# -*- coding: utf-8 -*-

import psycopg2

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestProductVFgCode(TransactionCase):

    def _restore_v_fg_codes(self, snapshot):
        for product_id, code in snapshot:
            self.env['product.product'].browse(product_id).write({'v_fg_code': code})

    def _borrow_products(self, count):
        products = self.env['product.product'].search(
            [('active', '=', True)],
            limit=count,
            order='id desc',
        )
        if len(products) < count:
            self.skipTest('Need at least %s active products in the database.' % count)
        snapshot = [(product.id, product.v_fg_code) for product in products]
        self.addCleanup(self._restore_v_fg_codes, snapshot)
        products.write({'v_fg_code': False})
        return products

    def _company_with_short_code(self, short_code):
        company = self.env.company
        snapshot = company.short_code
        self.addCleanup(company.write, {'short_code': snapshot})
        company.write({'short_code': short_code})
        return company

    def test_assign_ael_sequential(self):
        Product = self.env['product.product']
        self._company_with_short_code('AEL')
        start = Product._max_v_fg_suffix_for_prefix('18')
        p1, p2 = self._borrow_products(2)
        assigned = Product.assign_v_fg_codes(p1 | p2)
        self.assertEqual(len(assigned), 2)
        ordered = (p1 | p2).sorted('id')
        self.assertEqual(ordered[0].v_fg_code, Product._format_v_fg_code('18', start + 1))
        self.assertEqual(ordered[1].v_fg_code, Product._format_v_fg_code('18', start + 2))

    def test_prefix_mismatch_rejected(self):
        self._company_with_short_code('GDL')
        product = self._borrow_products(1)
        with self.assertRaises(ValidationError):
            product.v_fg_code = '18000099'

    def test_invalid_length_rejected(self):
        self._company_with_short_code('WBL')
        product = self._borrow_products(1)
        with self.assertRaises(ValidationError):
            product.v_fg_code = '370001'

    def test_unique_constraint(self):
        self._company_with_short_code('AEL')
        p1, p2 = self._borrow_products(2)
        duplicate_code = '1899999901'
        p1.v_fg_code = duplicate_code
        p1.flush()
        with self.assertRaises(psycopg2.IntegrityError):
            with self.env.cr.savepoint():
                p2.v_fg_code = duplicate_code
                p2.flush()
