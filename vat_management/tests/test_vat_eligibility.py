# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from datetime import date, datetime
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatEligibility(TransactionCase):

    def setUp(self):
        super(TestVatEligibility, self).setUp()
        self.Evaluator = self.env['vat.eligibility.evaluator']
        self.vat_manager = self.env.ref('base.user_admin')
        self.vat_manager.groups_id = [(4, self.env.ref('vat_management.group_vat_manager').id)]

        # Isolated company so evaluate_company does not scan GDL production pickings.
        self.company = self.env['res.company'].create({
            'name': 'VAT Elig Test Co',
        })
        warehouse = self.env['stock.warehouse'].search([
            ('company_id', '=', self.company.id),
        ], limit=1)
        if not warehouse:
            warehouse = self.env['stock.warehouse'].create({
                'name': 'VAT Elig WH',
                'code': 'VEW',
                'company_id': self.company.id,
            })
        self.picking_type = warehouse.out_type_id
        self.location_src = (
            self.picking_type.default_location_src_id
            or warehouse.lot_stock_id
        )
        self.location_dest = (
            self.picking_type.default_location_dest_id
            or self.env.ref('stock.stock_location_customers')
        )
        self.partner = self.env['res.partner'].create({
            'name': 'VAT Elig Customer',
            'company_id': self.company.id,
        })
        self.sales_team = self.env['crm.team'].create({
            'name': 'VAT Elig Team',
            'company_id': self.company.id,
        })

        self.fg_tag = self.env['product.tags'].search(
            [('vat_finished_goods', '=', True)], limit=1
        )
        if not self.fg_tag:
            self.fg_tag = self.env['product.tags'].create({
                'name': 'VAT FG Eligibility Test',
                'vat_finished_goods': True,
            })

        self.product_a = self._make_fg_product('Elig A', 100.0)
        self.product_b = self._make_fg_product('Elig B', 100.0)
        self.product_c = self._make_fg_product('Elig C', 100.0)

        self.cap = self.env['vat.eligibility.cap'].get_for_company(self.company)
        self.cap.with_context(vat_eligibility_cap_wizard=True).write({
            'daily_cap_percent': 30.0,
            'monthly_cap_percent': 30.0,
        })
        self.env['vat.eligibility.evaluator'].set_auto_eligibility_enabled(True)
        self._eval_scope = (date(2026, 9, 1), date(2026, 9, 30))

    def _evaluate_scope(self):
        start, end = self._eval_scope
        self.Evaluator.evaluate_scoped(self.company, start, end)

    def _make_fg_product(self, name, price):
        tmpl = self.env['product.template'].with_context(
            default_company_id=self.company.id,
        ).create({
            'name': name,
            'type': 'product',
            'categ_id': self.env.ref('product.product_category_all').id,
            'list_price': price,
            'company_id': self.company.id,
            'product_tags_ids': [(6, 0, self.fg_tag.ids)],
        })
        return tmpl.product_variant_id

    def _make_done_picking(
        self, product, qty, date_done, list_price=None, price_unit=None, with_sale_line=True,
    ):
        if list_price is not None:
            write_vals = {'list_price': list_price}
            if product.product_tmpl_id.state == 'approve':
                write_vals['state'] = 'approve'
            product.product_tmpl_id.write(write_vals)
        unit = price_unit if price_unit is not None else (
            list_price if list_price is not None else product.list_price
        )
        sale_line = False
        sale_order = False
        if with_sale_line:
            sale_order = self.env['sale.order'].with_context(
                tracking_disable=True,
                mail_notrack=True,
            ).create({
                'partner_id': self.partner.id,
                'company_id': self.company.id,
                'team_id': self.sales_team.id,
                'warehouse_id': self.picking_type.warehouse_id.id,
            })
            sale_line = self.env['sale.order.line'].create({
                'order_id': sale_order.id,
                'product_id': product.id,
                'product_uom_qty': qty,
                'product_uom': product.uom_id.id,
                'price_unit': unit,
                'name': product.display_name,
            })
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.picking_type.id,
            'location_id': self.location_src.id,
            'location_dest_id': self.location_dest.id,
            'partner_id': self.partner.id,
            'company_id': self.company.id,
            'sale_id': sale_order.id if sale_order else False,
        })
        move_vals = {
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': qty,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'location_id': self.location_src.id,
            'location_dest_id': self.location_dest.id,
            'company_id': self.company.id,
        }
        if sale_line:
            move_vals['sale_line_id'] = sale_line.id
        move = self.env['stock.move'].create(move_vals)
        move.write({'state': 'done', 'quantity_done': qty})
        if not move.move_line_ids:
            self.env['stock.move.line'].create({
                'move_id': move.id,
                'picking_id': picking.id,
                'product_id': product.id,
                'product_uom_id': product.uom_id.id,
                'qty_done': qty,
                'location_id': self.location_src.id,
                'location_dest_id': self.location_dest.id,
                'company_id': self.company.id,
            })
        else:
            move.move_line_ids.write({'qty_done': qty})
        with patch.object(type(picking), '_vat_schedule_eligibility_job'):
            with patch.object(type(picking), '_vat_schedule_sale_credit'):
                picking.write({
                    'state': 'done',
                    'date_done': date_done,
                })
        return picking

    def test_cap_amount_uses_list_price_times_qty(self):
        picking = self._make_done_picking(
            self.product_a, 5.0, datetime(2026, 9, 21, 10, 0, 0),
            list_price=100.0, price_unit=999.0,
        )
        self.assertEqual(self.Evaluator.picking_cap_amount(picking), 500.0)

    def test_cap_amount_ignores_lines_without_sale_line(self):
        picking = self._make_done_picking(
            self.product_a, 5.0, datetime(2026, 9, 21, 10, 0, 0),
            list_price=100.0, with_sale_line=False,
        )
        self.assertEqual(self.Evaluator.picking_cap_amount(picking), 0.0)
        self._evaluate_scope()
        self.assertFalse(picking.vat_api_eligible)

    def test_example_daily_30_percent_pass_and_fail(self):
        """Docs example scaled: den 1000, already 200, candidate 50 → 25% pass."""
        day = datetime(2026, 9, 21, 8, 0, 0)
        p_big = self._make_done_picking(self.product_a, 7.5, day, list_price=100.0)  # 750
        p_elig = self._make_done_picking(
            self.product_b, 2.0, datetime(2026, 9, 21, 9, 0, 0), list_price=100.0
        )  # 200
        p_cand = self._make_done_picking(
            self.product_c, 0.5, datetime(2026, 9, 21, 10, 0, 0), list_price=100.0
        )  # 50
        p_elig.move_line_ids.write({'sale_sync_ok': True})
        p_elig.with_context(vat_eligibility_engine=True).write({'vat_api_eligible': True})

        self._evaluate_scope()
        self.assertTrue(p_cand.vat_api_eligible)
        self.assertFalse(p_big.vat_api_eligible)

        p_over = self._make_done_picking(
            self.product_a, 1.5, datetime(2026, 9, 21, 11, 0, 0), list_price=100.0
        )  # 150
        self._evaluate_scope()
        self.assertFalse(p_over.vat_api_eligible)
        self.assertTrue(p_cand.vat_api_eligible)

    def test_later_synced_blocks_earlier_mark(self):
        early = self._make_done_picking(
            self.product_a, 1.0, datetime(2026, 9, 20, 10, 0, 0), list_price=100.0
        )
        late = self._make_done_picking(
            self.product_b, 1.0, datetime(2026, 9, 22, 10, 0, 0), list_price=100.0
        )
        late.move_line_ids.write({'sale_sync_ok': True})
        late.with_context(vat_eligibility_engine=True).write({'vat_api_eligible': True})
        self._evaluate_scope()
        self.assertFalse(early.vat_api_eligible)
        self.assertTrue(self.Evaluator.later_sale_synced_blocks(early))

    def test_cannot_manual_mark_when_sale_synced(self):
        picking = self._make_done_picking(
            self.product_a, 1.0, datetime(2026, 9, 21, 10, 0, 0), list_price=100.0
        )
        picking.move_line_ids.write({'sale_sync_ok': True})
        with self.assertRaises(UserError):
            picking.with_user(self.vat_manager).write({'vat_api_eligible': True})

    def test_cannot_manual_mark_when_later_synced(self):
        early = self._make_done_picking(
            self.product_a, 1.0, datetime(2026, 9, 20, 10, 0, 0), list_price=100.0
        )
        late = self._make_done_picking(
            self.product_b, 1.0, datetime(2026, 9, 22, 10, 0, 0), list_price=100.0
        )
        late.move_line_ids.write({'sale_sync_ok': True})
        with self.assertRaises(UserError):
            early.with_user(self.vat_manager).write({'vat_api_eligible': True})

    def test_cap_apply_caps_only_skips_re_evaluate(self):
        wizard = self.env['vat.eligibility.cap.change.wizard'].with_user(
            self.vat_manager
        ).create({
            'cap_id': self.cap.id,
            'daily_cap_percent': 15.0,
            'monthly_cap_percent': 15.0,
        })
        with patch.object(
            type(self.env['vat.eligibility.queue']), 'enqueue_scoped',
        ) as enqueue:
            wizard.action_apply_caps_only()
        enqueue.assert_not_called()
        self.assertEqual(self.cap.daily_cap_percent, 15.0)
        self.assertEqual(self.cap.monthly_cap_percent, 15.0)

    def test_cap_direct_write_blocked_wizard_applies(self):
        with self.assertRaises(UserError):
            self.cap.write({'daily_cap_percent': 10.0})
        wizard = self.env['vat.eligibility.cap.change.wizard'].with_user(
            self.vat_manager
        ).create({
            'cap_id': self.cap.id,
            'daily_cap_percent': 10.0,
            'monthly_cap_percent': 10.0,
        })
        with patch.object(
            type(self.env['vat.eligibility.queue']), 'enqueue_scoped',
        ) as enqueue:
            wizard.action_apply()
        enqueue.assert_called()
        self.assertEqual(self.cap.daily_cap_percent, 10.0)
        self.assertEqual(self.cap.monthly_cap_percent, 10.0)

    def test_lowering_cap_unmarks_unsent_on_recalc(self):
        day = datetime(2026, 9, 21, 10, 0, 0)
        filler = self._make_done_picking(self.product_a, 7.0, day, list_price=100.0)  # 700
        chosen = self._make_done_picking(
            self.product_b, 3.0, datetime(2026, 9, 21, 11, 0, 0), list_price=100.0
        )  # 300
        self._evaluate_scope()
        self.assertTrue(chosen.vat_api_eligible)
        self.assertFalse(filler.vat_api_eligible)

        wizard = self.env['vat.eligibility.cap.change.wizard'].with_user(
            self.vat_manager
        ).create({
            'cap_id': self.cap.id,
            'daily_cap_percent': 10.0,
            'monthly_cap_percent': 10.0,
            'scope_mode': 'date_range',
            'scope_date_start': self._eval_scope[0],
            'scope_date_end': self._eval_scope[1],
        })
        self.env['vat.eligibility.evaluator'].with_context(
            vat_eligibility_force_eval=True,
        ).evaluate_scoped(self.company, *self._eval_scope)
        self.assertFalse(chosen.vat_api_eligible)

    def test_vat_api_sent_not_unmarked_on_scoped_recalc(self):
        day = datetime(2026, 9, 21, 10, 0, 0)
        sent = self._make_done_picking(self.product_a, 1.0, day, list_price=100.0)
        sent.with_user(self.vat_manager).sudo().with_context(
            vat_eligibility_engine=True,
        ).write({
            'vat_api_eligible': True,
            'vat_api_sent': True,
        })
        wizard = self.env['vat.eligibility.cap.change.wizard'].with_user(
            self.vat_manager
        ).create({
            'cap_id': self.cap.id,
            'daily_cap_percent': 1.0,
            'monthly_cap_percent': 1.0,
            'scope_mode': 'date_range',
            'scope_date_start': self._eval_scope[0],
            'scope_date_end': self._eval_scope[1],
        })
        self.env['vat.eligibility.evaluator'].with_context(
            vat_eligibility_force_eval=True,
        ).evaluate_scoped(self.company, *self._eval_scope)
        self.assertTrue(sent.vat_api_eligible)
        self.assertTrue(sent.vat_api_sent)

    def test_evaluate_single_delivery_only_toggles_candidate(self):
        day = datetime(2026, 9, 21, 8, 0, 0)
        self._make_done_picking(self.product_a, 7.5, day, list_price=100.0)
        p_cand = self._make_done_picking(
            self.product_c, 0.5, datetime(2026, 9, 21, 10, 0, 0), list_price=100.0
        )
        self.Evaluator.evaluate_single_delivery(p_cand)
        self.assertTrue(p_cand.vat_api_eligible)

    def test_auto_eligibility_off_skips_queue_job(self):
        self.env['vat.eligibility.evaluator'].set_auto_eligibility_enabled(False)
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.picking_type.id,
            'location_id': self.location_src.id,
            'location_dest_id': self.location_dest.id,
            'partner_id': self.partner.id,
            'company_id': self.company.id,
        })
        with patch.object(type(picking), 'with_delay', return_value=picking) as delayed:
            with patch.object(type(picking), '_vat_schedule_sale_credit'):
                picking.write({
                    'state': 'done',
                    'date_done': datetime(2026, 9, 21, 12, 0, 0),
                })
        delayed.assert_not_called()

    def test_auto_eligibility_off_skips_evaluate_company(self):
        self.env['vat.eligibility.evaluator'].set_auto_eligibility_enabled(False)
        p = self._make_done_picking(
            self.product_a, 1.0, datetime(2026, 9, 21, 10, 0, 0), list_price=100.0
        )
        self._evaluate_scope()
        self.assertFalse(p.vat_api_eligible)

    def test_done_schedules_eligibility_job(self):
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.picking_type.id,
            'location_id': self.location_src.id,
            'location_dest_id': self.location_dest.id,
            'partner_id': self.partner.id,
            'company_id': self.company.id,
        })
        with patch.object(type(picking), 'with_delay', return_value=picking) as delayed:
            with patch.object(type(picking), '_vat_schedule_sale_credit'):
                picking.write({
                    'state': 'done',
                    'date_done': datetime(2026, 9, 21, 12, 0, 0),
                })
        delayed.assert_called()
        self.assertEqual(
            delayed.call_args.kwargs.get('channel'),
            'vat_eligibility',
        )
