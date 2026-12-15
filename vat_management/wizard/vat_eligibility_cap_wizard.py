# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatEligibilityCapChangeWizard(models.TransientModel):
    _name = 'vat.eligibility.cap.change.wizard'
    _description = 'Change VAT delivery eligibility caps'
    _inherit = 'vat.eligibility.scoped.mixin'

    cap_id = fields.Many2one(
        'vat.eligibility.cap',
        string='Cap settings',
        required=True,
        readonly=True,
    )
    daily_cap_percent = fields.Float(string='Daily cap %', required=True)
    monthly_cap_percent = fields.Float(string='Monthly cap %', required=True)

    @api.constrains('daily_cap_percent', 'monthly_cap_percent')
    def _check_percent_range(self):
        for wizard in self:
            for label, value in (
                (_('Daily cap %'), wizard.daily_cap_percent),
                (_('Monthly cap %'), wizard.monthly_cap_percent),
            ):
                if value < 0.0 or value > 100.0:
                    raise UserError(_('%s must be between 0 and 100.') % label)

    def _check_vat_manager(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can change VAT eligibility caps.'))

    def _write_cap_percents(self):
        self.ensure_one()
        cap = self.cap_id.sudo().with_context(vat_eligibility_cap_wizard=True)
        cap.write({
            'daily_cap_percent': self.daily_cap_percent,
            'monthly_cap_percent': self.monthly_cap_percent,
        })
        return cap

    def _notification_close(self, title, message):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    def action_apply_caps_only(self):
        """Save new %%; existing deliveries unchanged; new validates use new caps."""
        self.ensure_one()
        self._check_vat_manager()
        self._write_cap_percents()
        return self._notification_close(
            _('VAT eligibility caps'),
            _(
                'Caps updated to daily %(daily).2f%% / monthly %(monthly).2f%%. '
                'Existing deliveries were not re-evaluated. '
                'New done deliveries will use these caps when auto eligibility runs.'
            ) % {
                'daily': self.daily_cap_percent,
                'monthly': self.monthly_cap_percent,
            },
        )

    def action_apply(self):
        """Save new %% and queue scoped re-evaluation on ``date_done``."""
        self.ensure_one()
        self._check_vat_manager()
        cap = self._write_cap_percents()
        date_start, date_end = self._eligibility_scope_bounds()
        self.env['vat.eligibility.queue'].enqueue_scoped(
            cap.company_id, date_start, date_end,
        )
        return self._notification_close(
            _('VAT eligibility caps'),
            _(
                'Caps updated to daily %(daily).2f%% / monthly %(monthly).2f%%. '
                'Re-evaluation for date done %(start)s–%(end)s was queued '
                '(check Queue Jobs).'
            ) % {
                'daily': self.daily_cap_percent,
                'monthly': self.monthly_cap_percent,
                'start': date_start,
                'end': date_end,
            },
        )
