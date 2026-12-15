# -*- coding: utf-8 -*-
"""Shared fixtures for product cost flow regression tests."""
import uuid
from unittest.mock import patch

from odoo import fields
from odoo.tests.common import SavepointCase, tagged


def round3(value):
    return float('{0:.3f}'.format(value))


@tagged('product_cost_flow')
class ProductCostFlowCommon(SavepointCase):
    """Average-cost product, warehouse stock, purchase helpers."""

    @classmethod
    def _pick_account(cls, user_type_xmlid, reconcile=None, prefer_ids=None):
        """Reuse existing COA accounts — creating new ones is blocked when
        coa_reports_config is enabled (account_dynamic_reports)."""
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
            # Last resort: any company account of that type ignoring reconcile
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
    def setUpClass(cls):
        super(ProductCostFlowCommon, cls).setUpClass()
        cls._vat_schedule_patch = patch(
            'odoo.addons.vat_management.models.vat_api_sync.ResPartner._vat_schedule_partners',
            lambda self: None,
        )
        cls._vat_schedule_patch.start()
        cls.addClassCleanup(cls._vat_schedule_patch.stop)
        cls.company = cls.env.company
        cls.uom_unit = cls.env.ref('uom.product_uom_unit')

        # Prefer accounts already wired on an average / real-time category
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

        # Input/output must not equal valuation (stock_account constraint)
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

        if donor and donor.property_stock_journal:
            cls.stock_journal = donor.property_stock_journal
        else:
            cls.stock_journal = cls.env['account.journal'].search([
                ('type', '=', 'general'),
                ('company_id', '=', cls.company.id),
            ], limit=1)

        # action_cost_apply hard-codes journal code 'STJ'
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
            'name': 'PCF Average %s' % uuid.uuid4().hex[:6],
        })
        # Company-dependent stock properties (force_company so Apply Cost SQL path reads them)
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
        cls.supplier_location = cls.env.ref('stock.stock_location_suppliers')

        cls.vendor = cls.env['res.partner'].create({
            'name': 'PCF Vendor %s' % uuid.uuid4().hex[:6],
            'supplier_rank': 1,
        })
        cls.cost_vendor = cls.env['res.partner'].create({
            'name': 'PCF Cost Vendor %s' % uuid.uuid4().hex[:6],
            'supplier_rank': 1,
        })
        # zb_partner_approve: approve after create (one record at a time)
        if 'state' in cls.env['res.partner']._fields:
            cls.vendor.write({'state': 'approved'})
            cls.cost_vendor.write({'state': 'approved'})

        # Service product used as cost particular
        cls.particular_product = cls.env['product.product'].create({
            'name': 'PCF Freight Particular',
            'type': 'service',
            'categ_id': cls.categ.id,
            'is_cost_particular': True,
            'property_account_income_id': cls.income_account.id,
        })
        cls.cost_particular = cls.env['purchase.order.cost.particulars'].create({
            'product_id': cls.particular_product.id,
            'is_calculate': True,
            'particular_type': 'both',
            'sequence': 1,
        })

    @classmethod
    def _unique(cls, prefix):
        return '%s-%s' % (prefix, uuid.uuid4().hex[:8])

    @classmethod
    def _create_product(cls, name=None, standard_price=0.0, other_cost=0.0):
        product = cls.env['product.product'].create({
            'name': name or cls._unique('PCF Product'),
            'type': 'product',
            'categ_id': cls.categ.id,
            'uom_id': cls.uom_unit.id,
            'uom_po_id': cls.uom_unit.id,
            'standard_price': standard_price,
            'other_cost': other_cost,
            # Avoid auto-bill hitting deprecated categ expense accounts
            'property_account_expense_id': cls.expense_account.id,
            'property_account_income_id': cls.income_account.id,
        })
        return product

    @classmethod
    def _seed_internal_stock(cls, product, qty, unit_cost=None, other_cost=None):
        """Put qty in warehouse stock and align other_cost on product + quants.

        Also creates an SVL so quantity_svl matches physical qty for AVCO.
        """
        unit_cost = unit_cost if unit_cost is not None else product.standard_price
        other_cost = other_cost if other_cost is not None else product.other_cost

        cls.env['stock.quant']._update_available_quantity(
            product, cls.stock_location, qty)

        product.other_cost = other_cost
        if unit_cost:
            product.with_context(force_company=cls.company.id).sudo().write({
                'standard_price': unit_cost,
            })

        quants = cls.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        if quants:
            quants.sudo().write({'other_cost_rate': other_cost})

        # Opening valuation layer so AVCO has a valued qty base
        cls.env['stock.valuation.layer'].sudo().create({
            'product_id': product.id,
            'company_id': cls.company.id,
            'quantity': qty,
            'unit_cost': unit_cost or 0.0,
            'value': (unit_cost or 0.0) * qty,
            'remaining_qty': qty,
            'remaining_value': (unit_cost or 0.0) * qty,
            'description': 'PCF opening stock',
        })
        return quants

    def _internal_qty(self, product):
        return self.env['stock.picking']._internal_qty(product)

    def _other_cost_pool(self, product):
        quants = self.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        return sum(q.other_cost_rate * q.quantity for q in quants)

    def _assert_product_other_cost(self, product, expected, places=3):
        product.invalidate_cache()
        self.assertAlmostEqual(product.other_cost, expected, places=places)
        quants = self.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        for quant in quants:
            self.assertAlmostEqual(
                quant.other_cost_rate, expected, places=places,
                msg='quant %s other_cost_rate mismatch' % quant.id)

    def _create_purchase_order(self, product, qty, price_unit, po_type='local'):
        vals = {
            'partner_id': self.vendor.id,
            'order_line': [(0, 0, {
                'name': product.display_name,
                'product_id': product.id,
                'product_qty': qty,
                'product_uom': product.uom_po_id.id,
                'price_unit': price_unit,
                'date_planned': fields.Datetime.now(),
            })],
        }
        # po_type exists on custom_purchase_order
        if 'po_type' in self.env['purchase.order']._fields:
            vals['po_type'] = po_type
        return self.env['purchase.order'].create(vals)

    def _confirm_and_receive(self, po, qty_done=None):
        """Confirm PO and validate the incoming picking (optionally partial).

        Do not create move lines with qty_done on incoming: stock_barcode_manual_serial
        silently drops those creates. Write qty_done onto assign lines instead.
        """
        po.button_confirm()
        picking = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
        self.assertTrue(picking, 'Expected an incoming picking after confirm')
        picking = picking[0]
        picking.action_assign()
        for move in picking.move_lines:
            done = qty_done if qty_done is not None else move.product_uom_qty
            if move.move_line_ids:
                first = move.move_line_ids[0]
                first.qty_done = done
                (move.move_line_ids - first).write({'qty_done': 0.0})
            else:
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
        res = picking.with_context(skip_manual_untracked_fill=True).button_validate()
        # Immediate transfer / backorder / manual-untracked wizards
        while isinstance(res, dict) and res.get('res_model'):
            model = res['res_model']
            wiz = self.env[model].browse(res['res_id'])
            if model == 'stock.immediate.transfer':
                res = wiz.process()
            elif model == 'stock.backorder.confirmation':
                res = wiz.process()
            elif model == 'stock.manual.untracked.transfer':
                res = wiz.process()
            else:
                break
        return picking

    def _prepare_other_cost_apply(self, po, latest_other_cost):
        """Distribute latest_other_cost onto the first storable line and add cost particular."""
        line = po.order_line.filtered(lambda l: l.product_id.type != 'service')[:1]
        self.assertTrue(line)
        # other_cost is readonly on the field; use SQL so Apply Cost's raw SUM sees values
        self.env.cr.execute("""
            UPDATE purchase_order_line
               SET other_cost = %s,
                   other_cost_rate = %s,
                   latest_other_cost = %s,
                   fixed_cost = %s
             WHERE id = %s
        """, (
            latest_other_cost,
            latest_other_cost / line.product_qty if line.product_qty else 0.0,
            latest_other_cost,
            latest_other_cost,
            line.id,
        ))
        line.invalidate_cache([
            'other_cost', 'other_cost_rate', 'latest_other_cost', 'fixed_cost',
        ])
        self.env['purchase.order.cost.line'].create({
            'po_id': po.id,
            'po_cost_particular_id': self.cost_particular.id,
            'vendor_id': self.cost_vendor.id,
            'total_amount': latest_other_cost,
            'actual_amount': latest_other_cost,
            'is_other_cost_apply': False,
            'reference': 'PCF-TEST',
            'debit_acc_id': self.income_account.id,
        })
        po.write({
            'is_cost_distribution_apply': True,
            'is_other_cost_apply': False,
        })
        return line

    def _expected_diluted_other_cost(self, old_oc, qty_before, qty_in):
        return round3(
            self.env['stock.picking']._weighted_avg_other_cost(
                old_oc, qty_before, 0.0, qty_in))

    def _expected_apply_other_cost(self, product, latest_other_cost):
        qty_after = self._internal_qty(product)
        pool = self._other_cost_pool(product)
        return round3((pool + latest_other_cost) / qty_after)

    def _create_and_validate_outgoing(self, products_qty):
        """products_qty: list of (product, qty) tuples."""
        picking_type = self.warehouse.out_type_id
        src_loc = (
            picking_type.default_location_src_id
            or self.warehouse.lot_stock_id
        )
        dest_loc = picking_type.default_location_dest_id or self.env.ref(
            'stock.stock_location_customers',
        )
        customer = self.env['res.partner'].create({
            'name': self._unique('PCF Customer'),
            'customer_rank': 1,
        })
        if 'state' in customer._fields:
            customer.write({'state': 'approved'})

        move_cmds = []
        for product, qty in products_qty:
            move_cmds.append((0, 0, {
                'name': product.display_name,
                'product_id': product.id,
                'product_uom': product.uom_id.id,
                'product_uom_qty': qty,
                'location_id': src_loc.id,
                'location_dest_id': dest_loc.id,
            }))
        picking = self.env['stock.picking'].create({
            'picking_type_id': picking_type.id,
            'location_id': src_loc.id,
            'location_dest_id': dest_loc.id,
            'partner_id': customer.id,
            'move_lines': move_cmds,
        })
        picking.action_confirm()
        picking.action_assign()
        for move in picking.move_lines:
            if move.move_line_ids:
                move.move_line_ids[0].qty_done = move.product_uom_qty
            else:
                ml = self.env['stock.move.line'].create({
                    'move_id': move.id,
                    'picking_id': picking.id,
                    'product_id': move.product_id.id,
                    'product_uom_id': move.product_uom.id,
                    'location_id': move.location_id.id,
                    'location_dest_id': move.location_dest_id.id,
                    'product_uom_qty': move.product_uom_qty,
                })
                ml.qty_done = move.product_uom_qty
        res = picking.with_context(skip_manual_untracked_fill=True).button_validate()
        while isinstance(res, dict) and res.get('res_model'):
            model = res['res_model']
            wiz = self.env[model].browse(res['res_id'])
            if model == 'stock.immediate.transfer':
                res = wiz.process()
            elif model == 'stock.backorder.confirmation':
                res = wiz.process()
            elif model == 'stock.manual.untracked.transfer':
                res = wiz.process()
            else:
                break
        self.assertEqual(picking.state, 'done')
        return picking
