# -*- coding: utf-8 -*-
"""Regression: SO shop sync on assign must not break sales return locations / STJ."""
import uuid
from unittest import SkipTest

from odoo.tests import tagged
from odoo.tests.common import SavepointCase


@tagged('post_install', '-at_install', 'lot_serial_traceability')
class TestSaleReturnShopSync(SavepointCase):

    @classmethod
    def setUpClass(cls):
        super(TestSaleReturnShopSync, cls).setUpClass()
        if 'shop_id' not in cls.env['sale.order']._fields:
            raise SkipTest('custom_sale (shop_id) is required for these tests')
        if 'sale_line_id' not in cls.env['stock.move']._fields:
            raise SkipTest('sale_stock is required for these tests')

        cls.company = cls.env.company
        cls.uom = cls.env.ref('uom.product_uom_unit')
        cls.customer_loc = cls.env.ref('stock.stock_location_customers')
        cls.wh = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.company.id),
        ], limit=1)
        cls.stock_loc = cls.wh.lot_stock_id
        cls.shop_loc = cls.env['stock.location'].create({
            'name': 'LST Shop %s' % uuid.uuid4().hex[:6],
            'location_id': cls.stock_loc.location_id.id,
            'usage': 'internal',
        })
        partner_domain = [
            ('customer_rank', '>', 0),
            '|', ('company_id', '=', False), ('company_id', '=', cls.company.id),
        ]
        if 'state' in cls.env['res.partner']._fields:
            partner_domain.append(('state', '=', 'approved'))
        cls.partner = cls.env['res.partner'].search(partner_domain, limit=1)
        if not cls.partner:
            cls.partner = cls.env['res.partner'].search([
                ('customer_rank', '>', 0),
                '|', ('company_id', '=', False), ('company_id', '=', cls.company.id),
            ], limit=1)
        if not cls.partner:
            raise SkipTest('No customer partner available for sales return tests')

        cls._setup_stock_accounts()

    @classmethod
    def _pick_account(cls, user_type_xmlid, reconcile=None, prefer_ids=None):
        Account = cls.env['account.account']
        prefer_ids = [i for i in (prefer_ids or []) if i]
        if prefer_ids:
            found = Account.browse(prefer_ids).filtered(
                lambda a: a.company_id.id == cls.company.id and not a.deprecated)
            if found:
                return found[0]
        domain = [
            ('user_type_id', '=', cls.env.ref(user_type_xmlid).id),
            ('company_id', '=', cls.company.id),
            ('deprecated', '=', False),
        ]
        if reconcile is not None:
            domain.append(('reconcile', '=', reconcile))
        account = Account.search(domain, limit=1)
        if not account:
            account = Account.search([
                ('user_type_id', '=', cls.env.ref(user_type_xmlid).id),
                ('company_id', '=', cls.company.id),
                ('deprecated', '=', False),
            ], limit=1)
        if not account:
            raise AssertionError('Missing account for %s' % user_type_xmlid)
        return account

    @classmethod
    def _setup_stock_accounts(cls):
        donor = cls.env['product.category'].search([
            ('property_cost_method', '=', 'average'),
            ('property_valuation', '=', 'real_time'),
            ('property_stock_valuation_account_id', '!=', False),
            ('property_stock_account_input_categ_id', '!=', False),
            ('property_stock_account_output_categ_id', '!=', False),
        ], limit=1)

        cls.stock_input_account = cls._pick_account(
            'account.data_account_type_current_assets',
            reconcile=True,
            prefer_ids=[donor.property_stock_account_input_categ_id.id] if donor else None)
        cls.stock_output_account = cls._pick_account(
            'account.data_account_type_current_assets',
            reconcile=True,
            prefer_ids=[donor.property_stock_account_output_categ_id.id] if donor else None)
        cls.stock_valuation_account = cls._pick_account(
            'account.data_account_type_current_assets',
            reconcile=False,
            prefer_ids=[donor.property_stock_valuation_account_id.id] if donor else None)

        used = {cls.stock_valuation_account.id}
        for attr in ('stock_input_account', 'stock_output_account'):
            acc = getattr(cls, attr)
            if acc.id in used or acc.id == cls.stock_valuation_account.id:
                replacement = cls.env['account.account'].search([
                    ('user_type_id', '=', cls.env.ref(
                        'account.data_account_type_current_assets').id),
                    ('company_id', '=', cls.company.id),
                    ('deprecated', '=', False),
                    ('id', 'not in', list(used | {cls.stock_valuation_account.id})),
                ], limit=1)
                if not replacement:
                    raise AssertionError('Need distinct stock GL accounts')
                setattr(cls, attr, replacement)
            used.add(getattr(cls, attr).id)

        cls.expense_account = cls._pick_account('account.data_account_type_expenses')
        cls.income_account = cls._pick_account('account.data_account_type_revenue')
        cls.stock_journal = cls.env['account.journal'].search([
            ('code', '=', 'STJ'),
            ('company_id', '=', cls.company.id),
        ], limit=1)
        if not cls.stock_journal:
            cls.stock_journal = cls.env['account.journal'].create({
                'name': 'Stock Journal STJ',
                'code': 'STJ',
                'type': 'general',
                'company_id': cls.company.id,
            })

        cls.categ = cls.env['product.category'].create({
            'name': 'LST Return %s' % uuid.uuid4().hex[:6],
        })
        cls.categ.with_context(force_company=cls.company.id).write({
            'property_cost_method': 'average',
            'property_valuation': 'real_time',
            'property_stock_account_input_categ_id': cls.stock_input_account.id,
            'property_stock_account_output_categ_id': cls.stock_output_account.id,
            'property_stock_valuation_account_id': cls.stock_valuation_account.id,
            'property_stock_journal': cls.stock_journal.id,
            'property_account_expense_categ_id': cls.expense_account.id,
            'property_account_income_categ_id': cls.income_account.id,
        })

    @classmethod
    def _create_product(cls, qty_at_shop=10.0, unit_cost=10.0):
        product = cls.env['product.product'].create({
            'name': 'LST Product %s' % uuid.uuid4().hex[:6],
            'type': 'product',
            'categ_id': cls.categ.id,
            'uom_id': cls.uom.id,
            'uom_po_id': cls.uom.id,
            'standard_price': unit_cost,
            'property_account_expense_id': cls.expense_account.id,
            'property_account_income_id': cls.income_account.id,
        })
        cls.env['stock.quant']._update_available_quantity(
            product, cls.shop_loc, qty_at_shop)
        cls.env['stock.valuation.layer'].sudo().create({
            'product_id': product.id,
            'company_id': cls.company.id,
            'quantity': qty_at_shop,
            'unit_cost': unit_cost,
            'value': unit_cost * qty_at_shop,
            'remaining_qty': qty_at_shop,
            'remaining_value': unit_cost * qty_at_shop,
            'description': 'LST opening stock',
        })
        return product

    def _create_sale_line(self, product, qty):
        so = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'shop_id': self.shop_loc.id,
        })
        line = self.env['sale.order.line'].create({
            'order_id': so.id,
            'product_id': product.id,
            'product_uom_qty': qty,
            'product_uom': product.uom_id.id,
            'price_unit': 100.0,
            'name': product.display_name,
        })
        return so, line

    def _validate_picking(self, picking):
        picking.action_assign()
        for move in picking.move_lines:
            qty = move.product_uom_qty
            if move.move_line_ids:
                move.move_line_ids[0].qty_done = qty
                (move.move_line_ids - move.move_line_ids[0]).write({'qty_done': 0.0})
            else:
                self.env['stock.move.line'].create({
                    'move_id': move.id,
                    'picking_id': picking.id,
                    'product_id': move.product_id.id,
                    'product_uom_id': move.product_uom.id,
                    'location_id': move.location_id.id,
                    'location_dest_id': move.location_dest_id.id,
                    'product_uom_qty': qty,
                    'qty_done': qty,
                })
        res = picking.with_context(
            skip_manual_untracked_fill=True,
            skip_sms=True,
        ).button_validate()
        while isinstance(res, dict) and res.get('res_model'):
            wiz = self.env[res['res_model']].browse(res['res_id'])
            if res['res_model'] == 'stock.immediate.transfer':
                res = wiz.process()
            elif res['res_model'] == 'stock.backorder.confirmation':
                res = wiz.process()
            elif res['res_model'] == 'stock.manual.untracked.transfer':
                res = wiz.process()
            else:
                break

    def _create_outgoing_delivery(self, sale_line, qty):
        product = sale_line.product_id
        ptype = self.wh.out_type_id
        picking = self.env['stock.picking'].create({
            'picking_type_id': ptype.id,
            'location_id': self.shop_loc.id,
            'location_dest_id': self.customer_loc.id,
            'partner_id': self.partner.id,
            'origin': sale_line.order_id.name,
        })
        self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': qty,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': ptype.id,
            'location_id': self.shop_loc.id,
            'location_dest_id': self.customer_loc.id,
            'sale_line_id': sale_line.id,
        })
        self._validate_picking(picking)
        return picking

    def test_delivery_still_syncs_source_to_shop(self):
        """Non-return moves with a sale line should still pick from the SO shop."""
        product = self._create_product()
        _so, sale_line = self._create_sale_line(product, 2.0)
        ptype = self.wh.out_type_id
        picking = self.env['stock.picking'].create({
            'picking_type_id': ptype.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': self.customer_loc.id,
            'partner_id': self.partner.id,
        })
        move = self.env['stock.move'].create({
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 2.0,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id,
            'picking_type_id': ptype.id,
            'location_id': self.stock_loc.id,
            'location_dest_id': self.customer_loc.id,
            'sale_line_id': sale_line.id,
        })
        picking.action_confirm()
        move._action_assign()
        self.assertEqual(
            move.location_id, self.shop_loc,
            'Delivery source should sync to SO shop before reservation',
        )
        self.assertEqual(picking.location_id, self.shop_loc)

    def test_sales_return_keeps_customer_source_on_assign(self):
        """Return moves must stay Customers -> shop so stock_account uses COGS reversal."""
        product = self._create_product(qty_at_shop=5.0)
        _so, sale_line = self._create_sale_line(product, 3.0)
        delivery = self._create_outgoing_delivery(sale_line, 3.0)

        wizard = self.env['stock.return.picking'].with_context(
            active_id=delivery.id,
            active_model='stock.picking',
        ).create({'picking_id': delivery.id, 'type': '1'})
        wizard._onchange_picking_id()
        self.assertTrue(wizard.product_return_moves, 'Return lines should be populated')
        new_picking_id, _pick_type = wizard._create_returns()
        return_picking = self.env['stock.picking'].browse(new_picking_id)
        return_move = return_picking.move_lines

        self.assertEqual(return_move.location_id, self.customer_loc)
        self.assertEqual(return_move.location_dest_id, self.shop_loc)

        return_picking.action_assign()
        return_move.invalidate_cache()

        self.assertEqual(
            return_move.location_id,
            self.customer_loc,
            'Return source must not be overwritten to shop on assign',
        )
        self.assertEqual(return_move.location_dest_id, self.shop_loc)
        self.assertEqual(
            return_picking.location_id,
            self.customer_loc,
            'Return picking source should remain Customers',
        )

    def test_sales_return_stj_credits_stock_output_not_input(self):
        """Validated sales return should reverse COGS (stock output), not stock input."""
        product = self._create_product(qty_at_shop=4.0, unit_cost=25.0)
        _so, sale_line = self._create_sale_line(product, 2.0)
        delivery = self._create_outgoing_delivery(sale_line, 2.0)

        wizard = self.env['stock.return.picking'].with_context(
            active_id=delivery.id,
            active_model='stock.picking',
        ).create({'picking_id': delivery.id, 'type': '1'})
        wizard._onchange_picking_id()
        self.assertTrue(wizard.product_return_moves, 'Return lines should be populated')
        new_picking_id, _pick_type = wizard._create_returns()
        return_picking = self.env['stock.picking'].browse(new_picking_id)

        self._validate_picking(return_picking)
        return_move = return_picking.move_lines
        stj = self.env['account.move'].search([
            ('stock_move_id', '=', return_move.id),
            ('state', '=', 'posted'),
        ], limit=1)
        self.assertTrue(stj, 'Expected a posted stock journal entry for the return move')

        credit_lines = stj.line_ids.filtered(lambda l: l.credit > 0)
        self.assertTrue(credit_lines)
        credit_accounts = credit_lines.mapped('account_id')
        self.assertIn(
            self.stock_output_account,
            credit_accounts,
            'Return STJ should credit stock output (COGS), got %s'
            % credit_accounts.mapped('code'),
        )
        self.assertNotIn(
            self.stock_input_account,
            credit_accounts,
            'Return STJ must not credit stock input',
        )
