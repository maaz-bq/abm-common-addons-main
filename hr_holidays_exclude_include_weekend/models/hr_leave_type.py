from odoo import fields, models


class HrLeaveType(models.Model):
    _inherit = 'hr.leave.type'

    exclude_weekends = fields.Boolean(
        string='Exclude Weekends',
        default=True,
        help=(
            'If enabled, weekends are skipped in leave days'
            ' calculation.'
        ),
    )
