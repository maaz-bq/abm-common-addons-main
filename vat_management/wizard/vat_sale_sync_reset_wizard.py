# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatSaleSyncResetWizard(models.TransientModel):
    _name = 'vat.sale.sync.reset.wizard'
    _description = 'Reset VAT sale_sync_ok on delivery move lines'

    picking_ids = fields.Many2many(
        comodel_name='stock.picking',
        string='Deliveries',
        required=True,
        readonly=True,
    )
    picking_count = fields.Integer(compute='_compute_counts')
    line_count = fields.Integer(compute='_compute_counts')
    warning_message = fields.Char(compute='_compute_warning_message')

    @api.depends('picking_ids')
    def _compute_counts(self):
        for wizard in self:
            wizard.picking_count = len(wizard.picking_ids)
            lines = wizard.picking_ids.mapped('move_line_ids').filtered('sale_sync_ok')
            wizard.line_count = len(lines)

    @api.depends('picking_count', 'line_count')
    def _compute_warning_message(self):
        for wizard in self:
            wizard.warning_message = _(
                'Reset sale_sync_ok on all move lines under %s selected '
                'delivery(ies) (%s synced line(s) today)? '
                'Those lines will be eligible for sale VAT send again.'
            ) % (wizard.picking_count, wizard.line_count)

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        lines = self.picking_ids.mapped('move_line_ids').filtered('sale_sync_ok')
        if lines:
            lines.write({'sale_sync_ok': False})
        sent = self.picking_ids.filtered('vat_api_sent')
        if sent:
            sent.with_context(
                vat_allow_clear_vat_api_sent=True,
                vat_api_skip_sent_check=True,
            ).write({'vat_api_sent': False})
        self.picking_ids._vat_recompute_vat_api_sent()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sale sync reset'),
                'message': _(
                    'Cleared sale_sync_ok on %s move line(s) across %s delivery(ies).'
                ) % (len(lines), len(self.picking_ids)),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
