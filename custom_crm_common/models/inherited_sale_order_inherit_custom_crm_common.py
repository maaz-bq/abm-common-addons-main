from odoo import api, fields, models, _


class SaleOrder(models.Model):
    _inherit = "sale.order"
    _description = "Sale Order"

    sales_offer_id = fields.Many2one('sale.offer', string='Sales Offer', ondelete='restrict')
