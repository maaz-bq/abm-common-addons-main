from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class UomConverterWizard(models.TransientModel):
    _name = 'uom.converter.wizard'
    _description = "UoM Converter Wizard"

    from_value = fields.Float(string='From Value')
    from_unit_id = fields.Many2one('uom.uom', string='From Unit')
    rate = fields.Float(string='Rate')
    to_value = fields.Float('To Value')
    to_unit_id = fields.Many2one('uom.uom', string='To Unit')

    @api.constrains('rate')
    def _constrains_rate(self):
        for rec in self:
            if rec.rate <= 0:
                raise ValidationError(_('Rate can not be less than or equal to zero.'))

    @api.onchange('from_value', 'rate')
    def _onchange_to_value(self):
        self.to_value = self.from_value * self.rate
