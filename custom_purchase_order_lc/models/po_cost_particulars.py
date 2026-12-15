from odoo import models, fields, api
from odoo.addons.helper import validator


class PoCostParticulars(models.Model):
    _name = "purchase.order.cost.particulars"
    _description = "Purchase Order Cost Particulars"
    _order = "sequence"
    
    sequence = fields.Integer(index=True, help="Give the sequence no.", default=1)
    product_id = fields.Many2one('product.product', string="Product",required=True, domain="[('is_cost_particular', '=', 'True')]" )
    name = fields.Char(string='Name', related='product_id.name')
    is_calculate = fields.Boolean(default=True, string="Is Calculate?")
    particular_type = fields.Selection([
        ('local', 'LOCAL'),
        ('foreign', 'FOREIGN'),
        ('both', 'BOTH')
    ], string='Type', copy=False, default='local')
    daybook_acc_id = fields.Many2one('account.account', string="Day Book Account")
    apply_cost_acc_id = fields.Many2one('account.account',related="product_id.property_account_income_id", string="Apply Cost Account")

    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):
        for rec in self:        
            msg = 'Name "%s"' % rec.product_id.name
            envobj = self.env['purchase.order.cost.particulars']
            conditionlist = [('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
