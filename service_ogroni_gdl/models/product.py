from odoo import fields, models


class ProductProduct(models.Model):
    _inherit = "product.template"

    # minimum_stock_qty = fields.Float('Minimum Stock Qty')
    #brand = fields.Many2one('product.brand', 'Product Brand')
    app_sell = fields.Boolean(string='App Sell', default=False)
    dealer_price = fields.Float(string='Dealer Price')
    name_for_app_ecom = fields.Char(string='Name for App/E-commerce')
    complain_product = fields.Boolean(string='Complain Product', default=False)
    free_paid_type = fields.Selection([
        ('free_inst', 'Free Installation'),
        ('paid_inst', 'Paid Installation'),
        ('free_service', 'Free Service'),
        ('paid_service', 'Paid Service'),
        ('discount', 'Discount'),
    ], string='Free/Paid Type', default='', help="Free/Paid Type for service type products.")

class ProductCategory(models.Model):
    _inherit = "product.category"

    app_sell = fields.Boolean(string='App Sell', default=False)