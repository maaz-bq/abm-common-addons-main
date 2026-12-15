from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SMSRecipient(models.Model):
    _name = "sms.recipient"
    _inherit = ['mail.thread']
    _description = "Customer Registration SMS  Recipient"

    mobile = fields.Char(string='Mobile', track_visibility='onchange', required=True)
    name = fields.Char(string='Name', track_visibility='onchange')
    status = fields.Boolean(string='Status', default=True, track_visibility='onchange')

    @api.constrains('mobile')
    def _check_unique_mobile(self):
        if self.mobile:
            name = self.search([('mobile', '=ilike', self.mobile)])
            if len(name) > 1:
                msg = 'Mobile No - {0}, Please choose another.'.format(self.mobile)
                raise ValidationError(_(msg))
