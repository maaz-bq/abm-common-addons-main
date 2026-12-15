# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.vat_management.models.vat_api_http import totp_secret_from_env


class VatScopedSendWizard(models.TransientModel):
    _name = 'vat.scoped.send.wizard'
    _description = 'VAT scoped test send from deliveries'

    picking_ids = fields.Many2many(
        'stock.picking',
        string='Deliveries',
        domain=[
            ('picking_type_code', '=', 'outgoing'),
            ('state', '=', 'done'),
            ('vat_api_eligible', '=', True),
        ],
        required=True,
    )
    unit_count = fields.Integer(string='Units', compute='_compute_scope_counts', readonly=True)
    customer_count = fields.Integer(string='Customers', compute='_compute_scope_counts', readonly=True)
    product_count = fields.Integer(string='Products', compute='_compute_scope_counts', readonly=True)
    sale_line_count = fields.Integer(
        string='Sale order lines',
        compute='_compute_scope_counts',
        readonly=True,
    )
    result_message = fields.Text(string='Last Result', readonly=True)

    @api.depends('picking_ids')
    def _compute_scope_counts(self):
        Scope = self.env['vat.sync.scope']
        for wizard in self:
            wizard.unit_count = 0
            wizard.customer_count = 0
            wizard.product_count = 0
            wizard.sale_line_count = 0
            if not wizard.picking_ids:
                continue
            try:
                closure = Scope.closure_from_pickings(wizard.picking_ids)
            except UserError:
                continue
            summary = Scope.summarize_closure(closure)
            wizard.unit_count = summary['unit_count']
            wizard.customer_count = summary['customer_count']
            wizard.product_count = summary['product_count']
            wizard.sale_line_count = summary['sale_line_count']

    def _validate_send_prerequisites(self):
        config = self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)
        if not config:
            raise UserError(_('Configure an active VAT API Settings record first.'))
        if not totp_secret_from_env():
            raise UserError(_('TOTP_SECRET is not set in the server environment.'))

    def action_send_scoped(self):
        self._validate_send_prerequisites()
        if not self.picking_ids:
            raise UserError(_('Select at least one VAT-eligible delivery.'))
        run = self.env['vat.sync.scoped.run'].enqueue_from_pickings(self.picking_ids)
        self.write({
            'result_message': _(
                'Scoped test send queued as %s '
                '(%d units, %d customers, %d products, %d sale lines). '
                'Track under VAT Management → Scoped test sends.'
            ) % (
                run.name,
                run.unit_count,
                run.customer_count,
                run.product_count,
                run.sale_line_count,
            ),
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Scoped test send'),
            'res_model': 'vat.scoped.send.wizard',
            'view_mode': 'form',
            'target': 'new',
            'res_id': self.id,
        }

    @api.model
    def action_open_from_pickings(self, pickings):
        return {
            'type': 'ir.actions.act_window',
            'name': _('VAT scoped test send'),
            'res_model': 'vat.scoped.send.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_picking_ids': [(6, 0, pickings.ids)]},
        }
