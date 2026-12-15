from odoo import models, fields

class ProductCategoryInherit(models.Model):
    _inherit = 'product.category'
    _description = 'Product Category Inherit'

    loc_acc_ids = fields.One2many('cat.loc.acc.settings', 'cat_id', string='Location Account', requried=True)
    #is_saleable = fields.Boolean(string='Is Saleable?', default=False)


class CategoryLocationAccountSettings(models.Model):
    _name = 'cat.loc.acc.settings'
    _description = 'Category Location Account Settings'

    cat_id = fields.Many2one('product.category', string='Category', required=True)
    location_id = fields.Many2one('stock.location', string='Location', required=True)
    account_id = fields.Many2one('account.account', string='Chart of Accounts', required=True)

    _sql_constraints = [('unique_location', 'unique(cat_id, location_id)',
                         'Cannot use the same location!!! Please choose a different location.')]