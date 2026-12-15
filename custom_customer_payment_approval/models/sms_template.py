# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

CPA_SMS_TEMPLATE_CODES = frozenset({
    'payment_submitted',
    'payment_approved',
    'payment_rejected',
})


class SMSTemplate(models.Model):
    _inherit = 'sms.template'

    cpa_template_code = fields.Selection(
        selection=[
            ('payment_submitted', 'Payment Submitted'),
            ('payment_approved', 'Payment Approved'),
            ('payment_rejected', 'Payment Rejected'),
        ],
        string='Template Code',
        copy=False,
        index=True,
        help=(
            'Stable identifier used by Customer Payment Approval to find this '
            'template. If you delete a template, recreate it with the same '
            'code and model Account Payment to restore SMS sending.'
        ),
    )
    cpa_sms_enabled = fields.Boolean(
        string='Send SMS',
        default=True,
        help='When unchecked, no SMS is sent for this approval event.',
    )

    _sql_constraints = [
        (
            'cpa_template_code_unique',
            'unique(cpa_template_code)',
            'Each payment approval template code can only be used once.',
        ),
    ]

    @api.constrains('cpa_template_code', 'model')
    def _check_cpa_template_model(self):
        for template in self.filtered('cpa_template_code'):
            if template.model != 'account.payment':
                raise ValidationError(_(
                    'Payment approval template codes can only be used on '
                    'templates for model Account Payment.'
                ))
