# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, fields, models
from odoo.exceptions import UserError


class VatEligibilityReEvaluateWizard(models.TransientModel):
    _name = 'vat.eligibility.re_evaluate.wizard'
    _description = 'Re-evaluate VAT delivery eligibility in scope'
    _inherit = 'vat.eligibility.scoped.mixin'

    def action_re_evaluate(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can re-evaluate VAT delivery eligibility.'))
        date_start, date_end = self._eligibility_scope_bounds()
        self.env['vat.eligibility.queue'].enqueue_scoped(
            self.env.company, date_start, date_end,
        )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT delivery eligibility'),
                'message': _(
                    'Re-evaluation for date done %(start)s–%(end)s was queued '
                    '(check Queue Jobs).'
                ) % {
                    'start': date_start,
                    'end': date_end,
                },
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
