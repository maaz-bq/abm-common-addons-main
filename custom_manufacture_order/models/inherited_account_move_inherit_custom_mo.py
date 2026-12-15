from odoo import models, fields, api,_
from odoo.addons.helper import validator


class InheritedAccountMoveInheritCustomMO(models.Model):
    _inherit = 'account.move'

    mo_id = fields.Many2one('mrp.production', string='Manufacture Ref', ondelete="set null")
    sl_mo_id = fields.Many2one('single.line.mo2.head', string='Material Conversion Ref', ondelete="set null")