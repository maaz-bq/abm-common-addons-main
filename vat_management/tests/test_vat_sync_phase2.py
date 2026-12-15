# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSyncPhase2(TransactionCase):

    def setUp(self):
        super(TestVatSyncPhase2, self).setUp()
        self.env['vat.api.config'].search([('active', '=', True)]).write({'active': False})
        self.config = self.env['vat.api.config'].create({
            'name': 'Phase2 test',
            'active': True,
            'sync_phase2_enabled': True,
            'auto_sync_enabled': False,
        })
        self.env['vat.sync.gate'].init_gates()

    def test_gate_per_target_unique(self):
        gate = self.env['vat.sync.gate']._gate_for('unit')
        again = self.env['vat.sync.gate']._gate_for('unit')
        self.assertEqual(gate.id, again.id)

    def test_state_upsert_and_presend_h_key(self):
        uom = self.env['uom.uom'].search([], limit=1)
        if not uom:
            self.skipTest('No UoM in database')
        states = self.env['vat.sync.state'].upsert_from_records('unit', [uom.id])
        self.assertEqual(len(states), 1)
        row, err = states._prepare_row()
        self.assertFalse(err)
        if not row.get('UNITCODE'):
            states.mark_held('H-KEY', 'test')
            self.assertEqual(states.status, 'held')

    def test_gate_block_and_resume(self):
        gate = self.env['vat.sync.gate']._gate_for('customer')
        gate.action_block('API_VALIDATION', 'test block', request_id='req-1')
        self.assertEqual(gate.status, 'blocked')
        gate.with_context(resume_note='fixed in test').action_resume()
        self.assertEqual(gate.status, 'open')

    def test_state_upsert_allowed_for_purchase_user(self):
        """Phase 2 upsert runs as sudo; purchase users must not hit ACL on vat.sync.state."""
        line = self.env['stock.move.line'].search([
            ('picking_id.state', '=', 'done'),
            ('picking_id.picking_type_id.code', '=', 'incoming'),
            ('picking_id.purchase_id', '!=', False),
            ('qty_done', '>', 0),
            ('product_id', '!=', False),
        ], limit=1)
        if not line:
            self.skipTest('No purchase receipt move line in database.')
        purchase_user = self.env['res.users'].create({
            'name': 'VAT PO sync ACL test',
            'login': 'vat_po_sync_acl_%s' % self.env.cr.dbname,
            'groups_id': [(6, 0, [self.env.ref('purchase.group_purchase_user').id])],
        })
        states = self.env['vat.sync.state'].with_user(purchase_user).upsert_from_records(
            'purchase', [line.id],
        )
        self.assertEqual(len(states), 1)
        self.assertEqual(states.res_id, line.id)
        self.assertEqual(states.res_model, 'stock.move.line')

    def test_reset_for_retest_clears_last_sent_hash(self):
        uom = self.env['uom.uom'].search([], limit=1)
        if not uom:
            self.skipTest('No UoM in database')
        state = self.env['vat.sync.state'].upsert_from_records('unit', [uom.id])
        state.write({
            'status': 'sent_ok',
            'last_sent_hash': 'abc123',
            'hold_code': 'X',
        })
        state.reset_for_retest()
        self.assertEqual(state.status, 'pending')
        self.assertFalse(state.last_sent_hash)
        self.assertFalse(state.hold_code)

    def test_prepare_row_rejects_obsolete_sale_grain(self):
        """Invoice-line sale states must not call delivery _prepare_sale_row."""
        line = self.env['account.move.line'].search([
            ('move_id.type', '=', 'out_invoice'),
            ('product_id', '!=', False),
        ], limit=1)
        if not line:
            self.skipTest('No customer invoice line in database.')
        state = self.env['vat.sync.state'].create({
            'target': 'sale',
            'res_model': 'account.move.line',
            'res_id': line.id,
            'status': 'pending',
        })
        row, err = state._prepare_row()
        self.assertFalse(row)
        self.assertIn('Obsolete sync grain', err or '')
        retired = self.env['vat.sync.state']._retire_obsolete_grain_states('sale')
        self.assertIn(state.id, retired.ids)
        self.assertEqual(state.status, 'held')
        self.assertEqual(state.hold_code, 'H-GRAIN')

    def test_drain_negative_populate_limit_skips_populate(self):
        """Continuation drains must not re-upsert the full send domain."""
        run = self.env['vat.sync.drain.run'].create({
            'target': 'unit',
            'populate_limit': -1,
        })
        with patch.object(
            type(self.env['vat.sync.state']),
            'populate_from_wizard_domain',
            autospec=True,
        ) as populate:
            run._execute_drain()
            populate.assert_not_called()
        self.assertEqual(run.state, 'done')

    def test_retire_product_state_without_finished_goods_tag(self):
        fg_tag = self.env['product.tags'].search(
            [('vat_finished_goods', '=', True)], limit=1,
        )
        if not fg_tag:
            self.skipTest('No VAT finished-goods product tag in database.')
        Product = self.env['product.product'].with_context(active_test=False)
        non_fg = Product.search([
            ('state', '=', 'approve'),
            ('active', '=', True),
            ('product_tmpl_id.product_tags_ids.vat_finished_goods', '=', False),
        ], limit=1)
        if not non_fg:
            self.skipTest('No approved product without FG tag in database.')
        state = self.env['vat.sync.state'].create({
            'target': 'product',
            'res_model': 'product.product',
            'res_id': non_fg.id,
            'status': 'pending',
        })
        retired = self.env['vat.sync.state']._retire_states_outside_send_domain('product')
        self.assertIn(state.id, retired.ids)
        self.assertEqual(state.status, 'held')
        self.assertEqual(state.hold_code, 'H-DOMAIN')
        row, err = state._prepare_row()
        self.assertFalse(row)
        self.assertIn('outside the VAT send domain', err or '')

    def test_retire_sale_keeps_prior_month_eligible_pending(self):
        """H-DOMAIN retire must not use wizard default month (1st→today)."""
        from datetime import timedelta

        from odoo import fields as odoo_fields

        today = odoo_fields.Date.context_today(self.env.user)
        if isinstance(today, str):
            today = odoo_fields.Date.from_string(today)
        prior_month_end = today.replace(day=1) - timedelta(days=1)
        domain = self.env['vat.sale.delivery'].sale_tracked_move_line_domain()
        domain = domain + [
            ('picking_id.date_done', '<=', odoo_fields.Datetime.to_string(
                odoo_fields.Datetime.to_datetime(prior_month_end)
                + timedelta(days=1, microseconds=-1)
            )),
        ]
        line = self.env['stock.move.line'].search(domain, limit=1, order='id desc')
        if not line:
            self.skipTest('No prior-month eligible sale move line in database.')
        state = self.env['vat.sync.state'].search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', '=', line.id),
        ], limit=1)
        if state:
            state.write({
                'status': 'pending',
                'hold_code': False,
                'hold_detail': False,
            })
        else:
            state = self.env['vat.sync.state'].create({
                'target': 'sale',
                'res_model': 'stock.move.line',
                'res_id': line.id,
                'status': 'pending',
            })
        retired = self.env['vat.sync.state']._retire_states_outside_send_domain('sale')
        self.assertNotIn(state.id, retired.ids)
        self.assertEqual(state.status, 'pending')
        self.assertFalse(state.hold_code)

    def test_reconcile_customer_sync_ok_from_sent_ok_state(self):
        partner = self.env['res.partner'].search([
            ('parent_id', '=', False),
            ('state', '=', 'approved'),
            ('customer_sync_ok', '=', False),
        ], limit=1)
        if not partner:
            self.skipTest('No approved top-level customer with customer_sync_ok false.')
        state = self.env['vat.sync.state'].create({
            'target': 'customer',
            'res_model': 'res.partner',
            'res_id': partner.id,
            'status': 'sent_ok',
        })
        fixed = self.env['vat.sync.state']._reconcile_partner_sync_ok_from_sent_states(
            'customer',
        )
        self.assertIn(partner, fixed)
        self.assertTrue(partner.customer_sync_ok)

    def test_cancelled_state_not_revived_on_upsert(self):
        uom = self.env['uom.uom'].search([], limit=1)
        if not uom:
            self.skipTest('No UoM in database')
        state = self.env['vat.sync.state'].upsert_from_records('unit', [uom.id])
        state.action_cancel_selected()
        self.assertEqual(state.status, 'cancel')
        self.env['vat.sync.state'].upsert_from_records('unit', [uom.id])
        self.assertEqual(state.status, 'cancel')

    def test_reset_for_retest_rejects_cancelled(self):
        uom = self.env['uom.uom'].search([], limit=1)
        if not uom:
            self.skipTest('No UoM in database')
        state = self.env['vat.sync.state'].upsert_from_records('unit', [uom.id])
        state.action_cancel_selected()
        with self.assertRaises(UserError):
            state.reset_for_retest()

