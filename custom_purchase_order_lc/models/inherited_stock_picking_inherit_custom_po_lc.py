from odoo import models, fields, api, _
from datetime import date
from odoo.exceptions import UserError, ValidationError


class InheritedStockPickingInheritCustomPoLc(models.Model):
    _inherit = 'stock.picking'
    _description = "Inherited Stock Picking Inherit Custom Purchase Order Lc"

    po_lc_id = fields.Many2one("purchase.order.lc", string="PO LC", domain="[('state','in',['confirm','approve'],('po_id','=',False))")


class InheritedStockMoveInheritCustomPoLc(models.Model):
    _inherit = 'stock.move'
    _description = "Inherited Stock Move Inherit Custom Purchase Order Lc"

    other_cost = fields.Float(string='Other Cost', copy=False, default=0.0,)
    sales_price = fields.Float(string='Sales Price', compute='_compute_cost', copy=False, store=True, default=0.0)
    cost_price = fields.Float(string='Cost Price', compute='_compute_cost', copy=False, store=True, default=0.0)

    """
     When normal PO order -- other cost will not applied. journal calculation --> unit price will be PO unit price
     When returned PO order -- other cost will be applied. journal calculation -->  unit price will be AVCO cost price. not PO unit price
     When Sale normal and returned order -- other cost will be applied. journal calculation --> unit price will be AVCO cost price. not PO unit price
    """
    def _create_account_move_line(self, credit_account_id, debit_account_id, journal_id, qty, description, svl_id,
                                  cost):
        self.ensure_one()
        date = self._context.get('force_period_date', fields.Date.context_today(self))
        AccountMove = self.env['account.move'].with_context(default_journal_id=journal_id)
        move_lines = self._prepare_account_move_line(qty, cost, credit_account_id, debit_account_id, description)
        # print('_create_account_move_line fixed_discount..........', self.origin_returned_move_id)
        # print('_create_account_move_line fixed_discount..........', self.origin_returned_move_id.other_cost)
        # print('_create_account_move_line..........',self.other_cost)
        if self.picking_id.purchase_id:
            common_rows = self.env['custom.common.settings'].search([('key', '=', 'po_backdate_allowed')], limit=1)
            if common_rows.value:
                date = self.picking_id.purchase_id.date_order

            # when returned PO order -- other cost will be applied with AVCO cost price. not PO unit price
            if self.origin_returned_move_id.other_cost != 0:
                for data in move_lines:
                    try:
                        product_id = data[2]['product_id']
                    except Exception as e:
                        print(e)

                    product = self.env['product.product'].browse(product_id)

                    if product and product.other_cost:
                        qty = data[2]['quantity'] * -1
                        multiply_amount = product.other_cost * qty
                        if data[2]['debit'] != 0:
                            amount = data[2]['debit']
                            final_amount = amount + multiply_amount
                            data[2]['debit'] = final_amount
                        if data[2]['credit'] != 0:
                            amount = data[2]['credit']
                            final_amount = amount + multiply_amount
                            data[2]['credit'] = final_amount

            # when discount is available in po line ====================================
            if self.purchase_line_id.fixed_discount != 0:
                account_id = self.env['account.account'].search([('is_po_discount', '=', True)], limit=1)
                if not account_id:
                    raise UserError(_("Warning! Discount Account Required."))
                for data in move_lines:
                    amount = data[2]['credit']
                    final_amount = amount - self.purchase_line_id.fixed_discount
                    if data[2]['debit'] == 0:
                        data[2]['credit'] = final_amount
                move_lines.append(
                    (0, 0, {
                        'debit': 0,
                        'credit': self.purchase_line_id.fixed_discount,
                        'currency_id': False,
                        'partner_id': self.partner_id.id,
                        'name': 'Discount',
                        'account_id': account_id.id,
                    }),
                )

        if self.picking_id.sale_id:
            common_rows = self.env['custom.common.settings'].search([('key', '=', 'sale_backdate_allowed')], limit=1)
            if common_rows.value == True:
                date = self.picking_id.sale_id.date_order

            # sale delivery other cost apply both normal and returned order
            if self.product_id.other_cost != 0:
                for data in move_lines:
                    if data[2]['quantity'] < 0:
                        quantity = data[2]['quantity'] * -1
                    else:
                        quantity = data[2]['quantity'] * 1
                    multiply_amount = self.product_id.other_cost * quantity
                    if data[2]['debit'] != 0:
                        amount = data[2]['debit']
                        final_amount = amount + multiply_amount
                        data[2]['debit'] = final_amount
                    if data[2]['credit'] != 0:
                        amount = data[2]['credit']
                        final_amount = amount + multiply_amount
                        data[2]['credit'] = final_amount
        if move_lines:
            new_account_move = AccountMove.sudo().create({
                'journal_id': journal_id,
                'line_ids': move_lines,
                'date': date,
                'ref': description,
                'stock_move_id': self.id,
                'po_lc_id': self.picking_id.purchase_id.po_lc_id.id,
                'stock_valuation_layer_ids': [(6, None, [svl_id])],
                'type': 'entry',
                'picking_id': self.picking_id.id,
            })
            new_account_move.post()

    @api.depends('product_id')
    def _compute_cost(self):
        for rec in self:
            # rec.other_cost = rec.product_id.other_cost
            if rec.sale_line_id:
                rec.sales_price = rec.sale_line_id.price_unit
            else:
                rec.sales_price = rec.product_id.lst_price
            if rec.purchase_line_id:
                rec.cost_price = rec.purchase_line_id.price_unit
                # rec.other_cost = rec.purchase_line_id.other_cost / rec.purchase_line_id.product_qty
            else:
                rec.cost_price = rec.product_id.standard_price
                # rec.other_cost = rec.product_id.other_cost