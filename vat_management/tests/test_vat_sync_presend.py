# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.vat_management.models.vat_sync_presend import check_presend


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSyncPresend(TransactionCase):

    def setUp(self):
        super(TestVatSyncPresend, self).setUp()
        self.env['vat.api.config'].search([('active', '=', True)]).write({'active': False})
        self.env['vat.api.config'].create({
            'name': 'Presend test',
            'active': True,
            'sync_phase2_enabled': True,
        })
        self.env['vat.sync.gate'].init_gates()

    def test_h_key_whitespace(self):
        state = self.env['vat.sync.state'].create({
            'target': 'unit',
            'res_model': 'uom.uom',
            'res_id': 1,
            'record_name': 'Test UoM',
            'status': 'pending',
        })
        row = {'UNITCODE': ' 10001 '}
        code, msg = check_presend(state, row)
        self.assertEqual(code, 'H-KEY')

    def test_h_neg_quantity(self):
        state = self.env['vat.sync.state'].create({
            'target': 'sale',
            'res_model': 'stock.move.line',
            'res_id': 1,
            'record_name': 'Line',
            'status': 'pending',
        })
        row = {
            'ORDERNO': 'DO/0001',
            'PRODUCT_CODE': '1800000001',
            'CUSTOMER_CODE': 'C001',
            'PRODUCT_QTY': -1,
            'DELIVERYDATE': '2026-01-01',
        }
        code, msg = check_presend(state, row)
        self.assertEqual(code, 'H-NEG')

    def test_h_codelist_partytype(self):
        state = self.env['vat.sync.state'].create({
            'target': 'customer',
            'res_model': 'res.partner',
            'res_id': 1,
            'record_name': 'Partner',
            'status': 'pending',
        })
        row = {
            'CUSTOMERCODE': 'C001',
            'PARTYTYPEID': 99,
        }
        code, msg = check_presend(state, row)
        self.assertEqual(code, 'H-CODELIST')
