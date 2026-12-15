from odoo import models, fields, api, _


class ResPartnerInherit(models.Model):
    _inherit = 'res.partner'
    _description = "Res Partner Inherit"

    purchase_referal = fields.Many2one('res.users', string='Purchase Referal')




