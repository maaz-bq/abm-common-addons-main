# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatUnitSyncResetWizard(models.TransientModel):
    _name = 'vat.unit.sync.reset.wizard'
    _description = 'Reset VAT unit_sync_ok on UoMs'

    uom_ids = fields.Many2many(
        comodel_name='uom.uom',
        string='Units',
        required=True,
        readonly=True,
    )
    uom_count = fields.Integer(compute='_compute_uom_count')
    warning_message = fields.Char(compute='_compute_warning_message')

    @api.depends('uom_ids')
    def _compute_uom_count(self):
        for wizard in self:
            wizard.uom_count = len(wizard.uom_ids)

    @api.depends('uom_count')
    def _compute_warning_message(self):
        for wizard in self:
            wizard.warning_message = _(
                'Reset unit_sync_ok on %s selected unit(s)? '
                'They will be eligible for unit VAT send again.'
            ) % wizard.uom_count

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        uoms = self.uom_ids.filtered('unit_sync_ok')
        if uoms:
            uoms.write({'unit_sync_ok': False})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync reset'),
                'message': _('Cleared unit_sync_ok on %s unit(s).') % len(uoms),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
