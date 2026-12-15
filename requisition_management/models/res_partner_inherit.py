from odoo import models, fields


class ResPartnerInherit(models.Model):
    _inherit = "res.partner"
    _description = 'Res Partner Inherit'

    default_vendor_flag = fields.Boolean(default=False, string="Default Vendor Flag")
