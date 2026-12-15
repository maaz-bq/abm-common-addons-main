from odoo import api, fields, models
from odoo.addons.helper import validator


class ResUsers(models.Model):
    _inherit = 'res.users'

    po_type = fields.Selection([
        ('local', 'LOCAL'),
        ('foreign', 'FOREIGN')
    ], string='Purchase Usage Type', copy=False, default='local')
    is_purchaser = fields.Boolean(string='Purchaser', default=False)
    vendor_line_ids = fields.One2many('vendor.settings', 'user_id', string='Vendor List')


class VendorSettings(models.Model):
    _name = 'vendor.settings'
    _description = 'Vendor Settings'

    user_id = fields.Many2one('res.users', ondelete='cascade', string='Purchaser')
    vendor_id = fields.Many2one('res.partner', string='Vendor')
    vendor_type = fields.Selection([
        ('local', 'LOCAL'),
        ('foreign', 'FOREIGN')
    ], string='Vendor Type', related='vendor_id.vendor_type')

    @api.constrains('user_id', 'vendor_id')
    def _check_unique_constraint_vendor(self):
        for rec in self:
            msg = 'Vendor "%s"' % rec.vendor_id.name
            envobj = self.env['vendor.settings']
            conditionlist = [('user_id', '=', rec.user_id.id), ('vendor_id', '=', rec.vendor_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    def js_python_method(self, model_name):
        pass
