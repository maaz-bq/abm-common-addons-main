from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductCostHistoryAlertStakeholder(models.Model):
    _name = 'product.cost.history.alert.stakeholder'
    _description = 'Cost Change Alert Stakeholder Email'
    _order = 'id'

    settings_id = fields.Many2one(
        'product.cost.history.alert.settings',
        string='Settings',
        required=True,
        ondelete='cascade',
    )
    email = fields.Char(string='Email', required=True)

    @api.constrains('email')
    def _check_email(self):
        for rec in self:
            email = (rec.email or '').strip()
            if not email or '@' not in email:
                raise ValidationError(
                    _('Please enter a valid email address (e.g. name@company.com).')
                )