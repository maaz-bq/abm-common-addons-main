# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatPartnerSyncResetWizard(models.TransientModel):
    _name = 'vat.partner.sync.reset.wizard'
    _description = 'Reset VAT partner sync_ok flags'

    sync_kind = fields.Selection(
        selection=[
            ('customer', 'Customer sync'),
            ('supplier', 'Supplier sync'),
        ],
        required=True,
        readonly=True,
    )
    partner_ids = fields.Many2many(
        comodel_name='res.partner',
        string='Partners',
        required=True,
        readonly=True,
    )
    partner_count = fields.Integer(compute='_compute_partner_count')
    warning_message = fields.Char(compute='_compute_warning_message')

    @api.depends('partner_ids')
    def _compute_partner_count(self):
        for wizard in self:
            wizard.partner_count = len(wizard.partner_ids)

    @api.depends('sync_kind', 'partner_count')
    def _compute_warning_message(self):
        for wizard in self:
            if wizard.sync_kind == 'customer':
                wizard.warning_message = _(
                    'Reset customer_sync_ok on %s selected partner(s)? '
                    'They will be eligible for customer VAT send again.'
                ) % wizard.partner_count
            else:
                wizard.warning_message = _(
                    'Reset supplier_sync_ok on %s selected partner(s)? '
                    'They will be eligible for supplier VAT send again.'
                ) % wizard.partner_count

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        field = (
            'customer_sync_ok'
            if self.sync_kind == 'customer'
            else 'supplier_sync_ok'
        )
        partners = self.partner_ids.filtered(lambda p: p[field])
        if partners:
            partners.write({field: False})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync reset'),
                'message': _('Cleared %s on %s partner(s).') % (
                    field, len(partners),
                ),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
