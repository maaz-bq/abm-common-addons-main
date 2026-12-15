# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatPickingSentResetWizard(models.TransientModel):
    _name = 'vat.picking.sent.reset.wizard'
    _description = 'Reset VAT API Sent on deliveries (testing)'

    picking_ids = fields.Many2many(
        comodel_name='stock.picking',
        string='Deliveries',
        required=True,
        readonly=True,
    )
    picking_count = fields.Integer(compute='_compute_counts')
    sent_picking_count = fields.Integer(compute='_compute_counts')
    synced_line_count = fields.Integer(compute='_compute_counts')
    warning_message = fields.Char(compute='_compute_warning_message')

    @api.depends('picking_ids')
    def _compute_counts(self):
        for wizard in self:
            wizard.picking_count = len(wizard.picking_ids)
            wizard.sent_picking_count = len(wizard.picking_ids.filtered('vat_api_sent'))
            lines = wizard.picking_ids.mapped('move_line_ids').filtered(
                lambda line: line.sale_sync_ok or line.purchase_sync_ok,
            )
            wizard.synced_line_count = len(lines)

    @api.depends('picking_count', 'sent_picking_count', 'synced_line_count')
    def _compute_warning_message(self):
        for wizard in self:
            wizard.warning_message = _(
                'Testing reset on %(pickings)s picking(s): clears sale_sync_ok '
                'and purchase_sync_ok on %(lines)s move line(s) and VAT API Sent '
                'on %(sent)s picking(s). Use only on non-production or pilot '
                'databases before re-sending.'
            ) % {
                'pickings': wizard.picking_count,
                'lines': wizard.synced_line_count,
                'sent': wizard.sent_picking_count,
            }

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        lines = self.picking_ids.mapped('move_line_ids')
        sale_lines = lines.filtered('sale_sync_ok')
        purchase_lines = lines.filtered('purchase_sync_ok')
        if sale_lines:
            sale_lines.write({'sale_sync_ok': False})
        if purchase_lines:
            purchase_lines.write({'purchase_sync_ok': False})
        sent_pickings = self.picking_ids.filtered('vat_api_sent')
        if sent_pickings:
            sent_pickings.with_context(
                vat_allow_clear_vat_api_sent=True,
                vat_api_skip_sent_check=True,
            ).write({'vat_api_sent': False})
        self.picking_ids._vat_recompute_vat_api_sent()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT delivery sent reset'),
                'message': _(
                    'Cleared sync flags on %s move line(s) and VAT API Sent '
                    'on %s picking(s).'
                ) % (len(sale_lines) + len(purchase_lines), len(sent_pickings)),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
