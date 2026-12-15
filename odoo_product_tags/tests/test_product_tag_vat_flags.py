# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'odoo_product_tags')
class TestProductTagVatFlags(TransactionCase):

    def test_both_vat_flags_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.env['product.tags'].create({
                'name': 'VAT both flags',
                'vat_finished_goods': True,
                'vat_raw_materials': True,
            })

    def test_either_flag_or_neither_is_allowed(self):
        finished = self.env['product.tags'].create({
            'name': 'VAT finished only',
            'vat_finished_goods': True,
        })
        raw = self.env['product.tags'].create({
            'name': 'VAT raw only',
            'vat_raw_materials': True,
        })
        plain = self.env['product.tags'].create({
            'name': 'VAT neither',
        })
        self.assertTrue(finished.vat_finished_goods)
        self.assertFalse(finished.vat_raw_materials)
        self.assertTrue(raw.vat_raw_materials)
        self.assertFalse(raw.vat_finished_goods)
        self.assertFalse(plain.vat_finished_goods)
        self.assertFalse(plain.vat_raw_materials)
