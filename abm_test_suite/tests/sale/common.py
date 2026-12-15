# -*- coding: utf-8 -*-
"""Shared fixtures for ABM sales flow regression tests."""
import uuid

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import SavepointCase, tagged


def round3(value):
    return float('{0:.3f}'.format(value))


@tagged('abm_test_suite', 'sale_flow')
class SaleFlowCommon(SavepointCase):
    """Average-cost storable product, branch stock, SO / delivery helpers."""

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
            raise AssertionError(
                'No account found for %s on company %s' % (
                    user_type_xmlid, cls.company.id))
        return account

    @classmethod
    def _ensure_setting(cls, key, value=True):
        Settings = cls.env['custom.common.settings'].sudo()
        setting = Settings.search([('key', '=', key)], limit=1)
        if setting:
            setting.write({'value': value})
            return setting
        max_code = Settings.search([], order='code desc', limit=1).code or 0
        return Settings.create({
            'key': key,
            'value': value,
            'code': max_code + 1,
        })

    @classmethod
    def setUpClass(cls):
        super(SaleFlowCommon, cls).setUpClass()
        cls.company = cls.env.company
        cls.uom_unit = cls.env.ref('uom.product_uom_unit')

        if 'anglo_saxon_accounting' in cls.company._fields:
            cls.company.write({'anglo_saxon_accounting': True})

        cls._ensure_setting('hide_check_availability_warning', True)
        cls._ensure_setting('auto_invoice_post', False)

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
                    raise AssertionError('Need distinct stock input/output accounts')
                setattr(cls, attr, replacement)
            used.add(getattr(cls, attr).id)

        cls.expense_account = cls._pick_account('account.data_account_type_expenses')
        cls.income_account = cls._pick_account('account.data_account_type_revenue')

        stj = cls.env['account.journal'].search([
            ('code', '=', 'STJ'),
            ('company_id', '=', cls.company.id),
        ], limit=1)
        if not stj:
            stj = cls.env['account.journal'].create({
                'name': 'Stock Journal STJ',
                'code': 'STJ',
                'type': 'general',
                'company_id': cls.company.id,
            })
        cls.stock_journal = stj

        cls.categ = cls.env['product.category'].create({
            'name': 'ABM Test %s' % uuid.uuid4().hex[:6],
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

        cls.warehouse = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.company.id),
        ], limit=1)
        cls.stock_location = cls.warehouse.lot_stock_id
        cls.shop_location = cls.stock_location
        cls.customer_location = cls.env.ref('stock.stock_location_customers')

        cls.customer = cls._create_customer(approved=True, mobile='01700000001')
        cls.draft_customer = cls._create_customer(approved=False, mobile='01700000002')

        cls._grant_sales_return_group()

    @classmethod
    def _unique(cls, prefix):
        return '%s-%s' % (prefix, uuid.uuid4().hex[:8])

    @classmethod
    def _grant_sales_return_group(cls):
        group = cls.env.ref(
            'custom_common_settings.group_can_sales_return',
            raise_if_not_found=False,
        )
        if group:
            cls.env.user.sudo().write({'groups_id': [(4, group.id)]})

    @classmethod
    def _create_customer(cls, approved=True, mobile=None):
        partner = cls.env['res.partner'].sudo().create({
            'name': cls._unique('ABM Customer'),
            'customer_rank': 1,
            'mobile': mobile or '01700000000',
            'payment_method': 'cash',
            'credit_amount': 1000000,
            'credit_days': 365,
        })
        if approved and 'state' in cls.env['res.partner']._fields:
            if partner.state == 'draft' and hasattr(partner, 'action_verify'):
                partner.action_verify()
        return partner

    @classmethod
    def _create_product(cls, name=None, standard_price=0.0, other_cost=0.0,
                        product_type='product', tracking='none'):
        product = cls.env['product.product'].create({
            'name': name or cls._unique('ABM Product'),
            'type': product_type,
            'tracking': tracking,
            'categ_id': cls.categ.id,
            'uom_id': cls.uom_unit.id,
            'uom_po_id': cls.uom_unit.id,
            'standard_price': standard_price,
            'other_cost': other_cost,
            'property_account_expense_id': cls.expense_account.id,
            'property_account_income_id': cls.income_account.id,
            'sale_ok': True,
            'purchase_ok': True,
        })
        return product

    @classmethod
    def _create_service_product(cls, name=None, list_price=50.0):
        return cls._create_product(
            name=name or cls._unique('ABM Service'),
            product_type='service',
            standard_price=0.0,
        )

    @classmethod
    def _seed_internal_stock(cls, product, qty, location=None, unit_cost=None,
                             other_cost=None):
        location = location or cls.shop_location
        unit_cost = unit_cost if unit_cost is not None else product.standard_price
        other_cost = other_cost if other_cost is not None else product.other_cost

        cls.env['stock.quant']._update_available_quantity(product, location, qty)

        product.other_cost = other_cost
        if unit_cost:
            product.with_context(force_company=cls.company.id).sudo().write({
                'standard_price': unit_cost,
            })

        quants = cls.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('location_id', '=', location.id),
            ('quantity', '>', 0),
        ])
        if quants:
            quants.sudo().write({'other_cost_rate': other_cost})

        cls.env['stock.valuation.layer'].sudo().create({
            'product_id': product.id,
            'company_id': cls.company.id,
            'quantity': qty,
            'unit_cost': unit_cost or 0.0,
            'value': (unit_cost or 0.0) * qty,
            'remaining_qty': qty,
            'remaining_value': (unit_cost or 0.0) * qty,
            'description': 'ABM test opening stock',
        })
        return quants

    def _qty_at_location(self, product, location=None):
        location = location or self.shop_location
        self.env.cr.execute("""
            SELECT COALESCE(SUM(sq.quantity), 0)
              FROM stock_quant sq
             WHERE sq.product_id = %s
               AND sq.location_id = %s
               AND sq.quantity > 0
        """, (product.id, location.id))
        return self.env.cr.fetchone()[0] or 0.0

    def _reserved_at_location(self, product, location=None):
        location = location or self.shop_location
        self.env.cr.execute("""
            SELECT COALESCE(SUM(sq.reserved_quantity), 0)
              FROM stock_quant sq
             WHERE sq.product_id = %s
               AND sq.location_id = %s
        """, (product.id, location.id))
        return self.env.cr.fetchone()[0] or 0.0

    def _create_sale_order(self, lines, partner=None, shop_id=None, **extra):
        """lines: list of dicts with product_id, product_uom_qty, price_unit."""
        partner = partner or self.customer
        order_lines = []
        for line in lines:
            product = line['product_id']
            order_lines.append((0, 0, {
                'name': product.display_name,
                'product_id': product.id,
                'product_uom_qty': line.get('product_uom_qty', 1.0),
                'product_uom': product.uom_id.id,
                'price_unit': line.get('price_unit', 100.0),
                'discount': line.get('discount', 0.0),
            }))
        vals = {
            'partner_id': partner.id,
            'partner_invoice_id': partner.id,
            'partner_shipping_id': partner.id,
            'shop_id': (shop_id or self.shop_location).id,
            'sale_payment_method': 'cash',
            'order_line': order_lines,
        }
        vals.update(extra)
        return self.env['sale.order'].sudo().create(vals)

    def _confirm_so(self, so):
        so.sudo().action_confirm()
        so.invalidate_cache()
        return so

    def _refresh_availability(self, so):
        for line in so.order_line:
            line.check_availability()

    def _cancel_so(self, so, note='ABM test cancel'):
        for picking in so.picking_ids.filtered(lambda p: p.state != 'cancel'):
            if not picking.note:
                picking.write({'note': note})
        so.action_cancel()
        return so

    def _outgoing_pickings(self, so, done_only=False):
        domain = [
            ('sale_id', '=', so.id),
            ('picking_type_code', '=', 'outgoing'),
        ]
        if done_only:
            domain.append(('state', '=', 'done'))
        return self.env['stock.picking'].search(domain, order='id asc')

    def _set_move_done_qty(self, picking, qty_map):
        """qty_map: {product.record: qty_done}"""
        picking.action_assign()
        for move in picking.move_lines:
            done = qty_map.get(move.product_id, 0.0)
            if move.move_line_ids:
                first = move.move_line_ids[0]
                first.qty_done = done
                (move.move_line_ids - first).write({'qty_done': 0.0})
            elif done:
                ml = self.env['stock.move.line'].create({
                    'move_id': move.id,
                    'picking_id': picking.id,
                    'product_id': move.product_id.id,
                    'product_uom_id': move.product_uom.id,
                    'location_id': move.location_id.id,
                    'location_dest_id': move.location_dest_id.id,
                    'product_uom_qty': done,
                })
                ml.qty_done = done

    def _process_validate_wizards(self, res, backorder='create'):
        while isinstance(res, dict) and res.get('res_model'):
            model = res['res_model']
            wiz = self.env[model].browse(res['res_id'])
            if model == 'stock.immediate.transfer':
                res = wiz.process()
            elif model == 'stock.backorder.confirmation':
                if backorder == 'cancel':
                    res = wiz.process_cancel_backorder()
                else:
                    res = wiz.process()
            elif model == 'stock.manual.untracked.transfer':
                res = wiz.with_context(skip_manual_untracked_fill=True).process()
            else:
                break
        return res

    def _validate_picking(self, picking, qty_map, backorder='create'):
        self._set_move_done_qty(picking, qty_map)
        res = picking.with_context(
            skip_manual_untracked_fill=True,
        ).button_validate()
        self._process_validate_wizards(res, backorder=backorder)
        picking.invalidate_cache()
        return picking

    def _invoice_for_picking(self, picking, move_type='out_invoice'):
        return self.env['account.move'].search([
            ('picking_id', '=', picking.id),
            ('type', '=', move_type),
        ], limit=1)

    def _stock_journal_for_picking(self, picking):
        return self.env['account.move'].search([
            ('picking_id', '=', picking.id),
            ('type', '=', 'entry'),
        ])

    def _return_picking(self, picking, qty_map, to_refund=True, reason='ABM test return'):
        ReturnWizard = self.env['stock.return.picking']
        ctx = {
            'active_ids': picking.ids,
            'active_id': picking.id,
            'active_model': 'stock.picking',
        }
        wizard = ReturnWizard.with_context(**ctx).create({
            'picking_id': picking.id,
            'return_reason': reason,
            'type': '1',  # All Product — barcode mode clears return lines
        })
        wizard._onchange_picking_id()
        for line in wizard.product_return_moves:
            product = line.product_id
            if product in qty_map:
                line.quantity = qty_map[product]
                line.to_refund = to_refund
        res = wizard.create_returns()
        return_pick = self.env['stock.picking'].browse(res['res_id'])
        return return_pick
