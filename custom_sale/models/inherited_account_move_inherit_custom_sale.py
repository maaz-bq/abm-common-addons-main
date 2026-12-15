from odoo import models, fields, api


class InheritedAccountMoveInheritCustomSale(models.Model):
    _inherit = "account.move"
    _description = "Inherited Account Move Inherit Custom Sale"

    order_id = fields.Many2one('sale.order', string='Sale Order', ondelete='cascade', index=True, copy=False)


class InheritedAccountMoveReverseInheritCustomSale(models.TransientModel):
    _inherit = "account.move.reversal"
    _description = "Inherited Account Move Reversal"

    def reverse_moves(self):
        res = super(InheritedAccountMoveReverseInheritCustomSale, self).reverse_moves()
        if res['res_id']:
            move_id= self.env['account.move'].browse(res['res_id'])
            move_id.order_id = self.move_id.order_id
        return res