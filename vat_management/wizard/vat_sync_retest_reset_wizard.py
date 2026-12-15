# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.vat_management.models.vat_api_http import TARGET_MODELS
from odoo.addons.vat_management.models.vat_sync_constants import SYNC_TARGET_ORDER


class VatSyncRetestResetWizard(models.TransientModel):
    _name = 'vat.sync.retest.reset.wizard'
    _description = 'Reset VAT sync state for testing'

    target = fields.Selection(
        selection=list(TARGET_MODELS),
        string='Target',
        help='Leave empty when resetting all targets.',
    )
    reset_all_targets = fields.Boolean(
        string='Reset all targets',
        default=False,
        help='Reset sync state for every VAT target (unit, customer, product, …).',
    )
    clear_sent_codes = fields.Boolean(
        string='Clear sent-code registry',
        default=True,
        help='Remove vat.api.sent.code rows so Phase 1 bulk send treats codes as new.',
    )
    note = fields.Text(
        string='Reason',
        required=True,
        help='Short note that this reset is for testing only.',
    )

    @api.onchange('reset_all_targets')
    def _onchange_reset_all_targets(self):
        if self.reset_all_targets:
            self.target = False

    def action_confirm(self):
        self._check_manager()
        note = (self.note or '').strip()
        if not note:
            raise UserError(_('Enter a reason for this test reset.'))
        if not self.reset_all_targets and not self.target:
            raise UserError(_('Choose a target or enable “Reset all targets”.'))

        State = self.env['vat.sync.state'].sudo()
        Sent = self.env['vat.api.sent.code'].sudo()
        if self.reset_all_targets:
            state_count = State.reset_all_targets_for_retest()
            targets = [t for t, _label in TARGET_MODELS]
        else:
            state_count = State.reset_target_for_retest(self.target)
            targets = [self.target]

        sent_cleared = 0
        if self.clear_sent_codes:
            sent_rows = Sent.search([('target_model', 'in', targets)])
            sent_cleared = len(sent_rows)
            sent_rows.unlink()

        message = _(
            'Test reset done (%s). %s sync state row(s) set to Pending (last sent hash cleared). '
            '%s sent-code registry row(s) removed.'
        ) % (note, state_count, sent_cleared)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync reset'),
                'message': message,
                'type': 'warning',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    def _check_manager(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only a VAT Manager can reset sync state for testing.'))
