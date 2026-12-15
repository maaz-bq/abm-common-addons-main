from odoo import fields, models


class ProductPriceHistory(models.Model):
    _name = "product.price.history"
    _description = "Keeps history of product prices"
    _order = 'date desc'

    product_id = fields.Many2one('product.product', string='Product', required=True)
    date = fields.Datetime(string='Date', default=fields.Datetime.now, required=True)
    from_standard_price = fields.Float(string='From Standard Price', required=True)
    to_standard_price = fields.Float(string='To Standard Price', required=True)
    from_other_cost = fields.Float(string='From Other Cost', required=True)
    to_other_cost = fields.Float(string='To Other Cost', required=True)
    responsible_user = fields.Many2one('res.users', string='Responsible User', default=lambda self: self.env.user)
    source = fields.Selection([
        ('purchase', 'Purchase'),
        ('manufacture', 'Manufacture'),
        ('manual', 'Manual'),
    ], string='Source', required=True)