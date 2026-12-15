from odoo import api, exceptions, fields, models, _
from odoo.exceptions import ValidationError
import datetime
from odoo.addons.helper import validator


class AddMultiVendortWizard(models.TransientModel):
    _name = "add.multi.vendor.wizard"
    _description = "Add Multi Vendor"

    user_id = fields.Many2one('res.users', ondelete='cascade', string='Purchaser')
    vendor_ids = fields.Many2many('res.partner', string='Vendor')

    def save_multi_vendor_line(self):
        for rec in self.vendor_ids:
            print(rec)
            self.env['vendor.settings'].create({
                'user_id': self.user_id.id,
                'vendor_id': rec.id,
            })
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
