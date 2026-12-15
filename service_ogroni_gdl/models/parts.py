from odoo import fields, models, api
from odoo.addons.helper import validator

class PartsLabel(models.Model):
    _name = 'parts.label'
    _description = 'Parts Label'

    name = fields.Char(string='Name')
    product_id = fields.Many2one('product.product', string='Product', domain=[('type', '=', 'service'), ('state', '=', 'approve')])

    @api.constrains('product_id')
    def _check_unique_product(self):
        for rec in self:
            msg = '"%s"' % rec.product_id.display_name
            envobj = self.env['parts.label']
            conditionlist = [('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)