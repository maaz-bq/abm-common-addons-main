# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class VatProductSyncResetWizard(models.TransientModel):
    _name = 'vat.product.sync.reset.wizard'
    _description = 'Reset VAT product / raw material sync_ok flags'

    sync_kind = fields.Selection(
        selection=[
            ('product', 'Product sync'),
            ('raw_material', 'Raw material sync'),
        ],
        required=True,
        readonly=True,
    )
    product_ids = fields.Many2many(
        comodel_name='product.product',
        string='Products',
        required=True,
        readonly=True,
    )
    product_count = fields.Integer(compute='_compute_product_count')
    warning_message = fields.Char(compute='_compute_warning_message')

    @api.depends('product_ids')
    def _compute_product_count(self):
        for wizard in self:
            wizard.product_count = len(wizard.product_ids)

    @api.depends('sync_kind', 'product_count')
    def _compute_warning_message(self):
        for wizard in self:
            if wizard.sync_kind == 'product':
                wizard.warning_message = _(
                    'Reset product_sync_ok on %s selected product(s)? '
                    'They will be eligible for finished-goods VAT send again.'
                ) % wizard.product_count
            else:
                wizard.warning_message = _(
                    'Reset raw_material_sync_ok on %s selected product(s)? '
                    'They will be eligible for raw-material VAT send again.'
                ) % wizard.product_count

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        field = (
            'product_sync_ok'
            if self.sync_kind == 'product'
            else 'raw_material_sync_ok'
        )
        products = self.product_ids.filtered(lambda product: product[field])
        if products:
            products.write({field: False})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync reset'),
                'message': _('Cleared %s on %s product(s).') % (
                    field, len(products),
                ),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
