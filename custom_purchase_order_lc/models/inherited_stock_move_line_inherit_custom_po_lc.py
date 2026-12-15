from odoo import models, fields, _,api


class StockMoveLineInherit(models.Model):
    _inherit = 'stock.move.line'
    _description = "Stock Move Line Inherit"

    other_cost = fields.Float(string='Unit Other Cost', related='move_id.other_cost', store=True)
    sales_price = fields.Float(string='Sale Price', related='move_id.sales_price', store=True)
    cost_price = fields.Float(string='Cost Price', related='move_id.cost_price', store=True)
    price_unit = fields.Float(string='Price Unit', related='move_id.price_unit', store=True)
    total_cost = fields.Float(string='Total Cost', compute='_compute_total_cost')
    total_unit_price = fields.Float(string='Total Price', compute='_compute_total_cost')
    total_other_cost = fields.Float(string='Total Other Cost', compute='_compute_total_cost')
    po_id = fields.Many2one(string='PO Reference', related='picking_id.purchase_id', store=True)
    sale_id = fields.Many2one(string='Sale Order Reference', related='picking_id.sale_id', store=True)
    customer_id = fields.Many2one(string='Customer/Vendor', related='picking_id.partner_id', store=True)
    # vendor_id = fields.Many2one(string='Vendor', related='po_id.partner_id', store=True)
    # valuation_journal_id = fields.Many2one('account.move', compute='_compute_valuation_journal', copy=False, store=True)
    #
    # @api.depends('move_id', 'valuation_journal_id', 'product_id')
    # def _compute_valuation_journal(self):
    #     for rec in self:
    #         layer_obj = self.env['stock.valuation.layer'].search([('stock_move_id', '=', rec.move_id.id)], limit=1)
    #         rec.valuation_journal_id = layer_obj.account_move_id.id

    @api.depends('other_cost', 'qty_done', 'price_unit')
    def _compute_total_cost(self):
        for rec in self:
            total_price_unit = rec.price_unit * rec.qty_done
            total_other_cost = rec.other_cost
            rec.total_unit_price = total_price_unit
            rec.total_other_cost = total_other_cost * rec.qty_done
            rec.total_cost = total_price_unit + rec.total_other_cost

    def action_account_move_journal(self):
        account_move_obj = self.env['account.move'].search([('stock_move_id', '=', self.move_id.id)], limit=1)
        action_vals = {
            'name': _('Journal'),
            'domain': [('id', 'in', account_move_obj.id)],
            'res_model': 'account.move',
            'res_id': account_move_obj.id,
            'view_mode': 'form',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals

