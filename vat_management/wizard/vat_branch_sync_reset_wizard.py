# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatBranchSyncResetWizard(models.TransientModel):
    _name = 'vat.branch.sync.reset.wizard'
    _description = 'Reset VAT branch_sync_ok on stock locations'

    location_ids = fields.Many2many(
        comodel_name='stock.location',
        string='Locations',
        required=True,
        readonly=True,
    )
    location_count = fields.Integer(compute='_compute_location_count')
    warning_message = fields.Char(compute='_compute_warning_message')

    @api.depends('location_ids')
    def _compute_location_count(self):
        for wizard in self:
            wizard.location_count = len(wizard.location_ids)

    @api.depends('location_count')
    def _compute_warning_message(self):
        for wizard in self:
            wizard.warning_message = _(
                'Reset branch_sync_ok on %s selected location(s)? '
                'They will be eligible for branch VAT send again.'
            ) % wizard.location_count

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        locations = self.location_ids.filtered('branch_sync_ok')
        if locations:
            locations.write({'branch_sync_ok': False})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Reset VAT Branch Sync OK'),
                'message': _('Cleared branch_sync_ok on %s VAT sale branch location(s).') % len(locations),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
