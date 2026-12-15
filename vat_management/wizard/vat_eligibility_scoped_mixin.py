# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatEligibilityScopedMixin(models.AbstractModel):
    _name = 'vat.eligibility.scoped.mixin'
    _description = 'VAT eligibility date scope (date_done calendar month or range)'

    scope_mode = fields.Selection(
        selection=[
            ('calendar_month', 'Calendar month'),
            ('date_range', 'Date range'),
        ],
        string='Scope',
        required=True,
        default='calendar_month',
    )
    scope_month = fields.Date(
        string='Month (any day)',
        default=fields.Date.context_today,
        help='Deliveries are filtered by stock.picking.date_done in this calendar month.',
    )
    scope_date_start = fields.Date(string='Start date')
    scope_date_end = fields.Date(string='End date')

    @api.constrains('scope_mode', 'scope_month', 'scope_date_start', 'scope_date_end')
    def _check_scope_dates(self):
        for wizard in self:
            if wizard.scope_mode == 'date_range':
                if not wizard.scope_date_start or not wizard.scope_date_end:
                    raise UserError(_('Start and end dates are required for a date range scope.'))
                if wizard.scope_date_start > wizard.scope_date_end:
                    raise UserError(_('Start date must be on or before end date.'))

    def _eligibility_scope_bounds(self):
        """Return (date_start, date_end) inclusive calendar dates for date_done."""
        self.ensure_one()
        Evaluator = self.env['vat.eligibility.evaluator']
        if self.scope_mode == 'calendar_month':
            anchor = self.scope_month or fields.Date.context_today(self)
            start, end_exclusive = Evaluator._month_bounds(anchor)
            end_inclusive = end_exclusive - timedelta(days=1)
            return start, end_inclusive
        return self.scope_date_start, self.scope_date_end
