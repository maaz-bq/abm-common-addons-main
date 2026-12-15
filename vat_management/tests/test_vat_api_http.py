# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.vat_management.models.vat_api_http import (
    conflict_codes_from_message,
    generate_totp,
    product_vat_code,
    retry_after_seconds,
    row_key,
    split_rows,
    body_size,
    MAX_BODY_BYTES,
    unit_identifier_value,
)


@tagged('post_install', '-at_install', 'vat_management')
class TestVatApiHttp(TransactionCase):

    _uom_numeric_seq = 930_000_000

    def _next_numeric_uom_identifier(self):
        TestVatApiHttp._uom_numeric_seq += 1
        return str(TestVatApiHttp._uom_numeric_seq)

    def _sql_set_product_code(self, product, code):
        self.env.cr.execute(
            'UPDATE product_template SET product_code = %s WHERE id = %s',
            (code if code is not False else None, product.product_tmpl_id.id),
        )
        tmpl = product.product_tmpl_id
        tmpl.invalidate_cache(['product_code'], tmpl.ids)
        product.invalidate_cache(['product_code'], product.ids)

    def test_product_vat_code_uses_product_code(self):
        product = self.env['product.product'].search([('active', '=', True)], limit=1)
        if not product:
            self.skipTest('No active product.')
        snapshot = product.product_code
        self.addCleanup(lambda: self._sql_set_product_code(product, snapshot))
        self._sql_set_product_code(product, '1800000123')
        self.assertEqual(product_vat_code(product), '1800000123')
        self._sql_set_product_code(product, False)
        self.assertEqual(product_vat_code(product), '')
        self._sql_set_product_code(product, '/')
        self.assertEqual(product_vat_code(product), '')

    def test_unit_identifier_value_parses_unique_identifier(self):
        uom = self.env['uom.uom'].create({
            'name': 'VAT HTTP UoM %s' % self.env.cr.dbname,
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'bigger',
            'factor_inv': 1.0,
            'factor': 2.0,
            'rounding': 0.01,
            'unique_identifier': self._next_numeric_uom_identifier(),
        })
        self.assertEqual(unit_identifier_value(uom), int(uom.unique_identifier))
        uom.write({'unique_identifier': False})
        self.assertIsNone(unit_identifier_value(uom))
        self.assertIsNone(unit_identifier_value(self.env['uom.uom'].browse()))

    def test_generate_totp_six_digits(self):
        secret = 'C5GX6M3QGQWRWLK7'
        code = generate_totp(secret, for_time=1_600_000_000)
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

    def test_generate_totp_stable_for_same_window(self):
        secret = 'C5GX6M3QGQWRWLK7'
        t = 1_600_000_000
        self.assertEqual(generate_totp(secret, for_time=t), generate_totp(secret, for_time=t + 15))

    def test_conflict_codes_from_message(self):
        msg = 'Customer code already exists: C001, c002; S003'
        codes = conflict_codes_from_message(msg)
        self.assertEqual(codes, ['C001', 'c002', 'S003'])

    def test_conflict_codes_empty_when_no_colon(self):
        self.assertEqual(conflict_codes_from_message('bad request'), [])

    def test_split_rows_respects_batch_size(self):
        rows = [{'k': i} for i in range(5)]
        batches = split_rows(rows, batch_size=2)
        sizes = [len(b['rows']) for b in batches]
        self.assertEqual(sizes, [2, 2, 1])
        self.assertFalse(any(b['oversize'] for b in batches))

    def test_split_rows_oversize_single_row(self):
        big = {'x': 'a' * (MAX_BODY_BYTES + 100)}
        batches = split_rows([big], batch_size=100)
        self.assertEqual(len(batches), 1)
        self.assertTrue(batches[0]['oversize'])

    def test_body_size_under_limit_for_small_row(self):
        self.assertLess(body_size([{'UNITCODE': 'PCS'}]), MAX_BODY_BYTES)

    def test_row_key_composite_is_case_insensitive(self):
        key = row_key('purchase', {'CHALLAN_BENO': 'pur-001', 'ITEM_CODE': 'p001'})
        self.assertEqual(key, 'PUR-001|P001')

    def test_row_key_empty_when_part_missing(self):
        self.assertEqual(row_key('credit_note', {'NOTE_NO': 'CN-1'}), '')

    def test_retry_after_defaults_and_cap(self):
        self.assertEqual(retry_after_seconds({}, 429), 60)
        self.assertEqual(retry_after_seconds({}, 503), 10)
        self.assertEqual(retry_after_seconds({'retryAfter': 10}, 503), 10)
        self.assertEqual(retry_after_seconds({'retryAfter': 999}, 429), 60)
