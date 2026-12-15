# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
"""
Wizard: Create Assembly from Conversion Standard.
User selects standard, enters body + raw serials; validation then create assembly (state=assembled).
"""

from collections import defaultdict

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SlmoAssemblyCreateWizard(models.TransientModel):
    _name = 'slmo.assembly.create.wizard'
    _description = 'Create Assembly'

    std_head_id = fields.Many2one(
        'single.line.mo2.std.head', 'Conversion Standard',
        required=True, domain=[('state', '=', 'done')])
    product_id = fields.Many2one(
        'product.product', related='std_head_id.product_id', readonly=True)
    body_lot_id = fields.Many2one(
        'stock.production.lot', 'Body Serial/Lot',
        help='Primary body component (one of the raw materials below).')
    line_ids = fields.One2many(
        'slmo.assembly.create.wizard.line', 'wizard_id', 'Raw Material Serials')

    @api.model
    def default_get(self, fields_list):
        res = super(SlmoAssemblyCreateWizard, self).default_get(fields_list)
        if self.env.context.get('active_model') == 'single.line.mo2.std.head' and self.env.context.get('active_id'):
            std = self.env['single.line.mo2.std.head'].browse(self.env.context['active_id'])
            if std.exists():
                res['std_head_id'] = std.id
                if 'line_ids' in fields_list:
                    lines = []
                    for rm in std.rm_line_ids:
                        if rm.product_id.tracking in ('lot', 'serial'):
                            for _ in range(int(rm.qty)):
                                lines.append((0, 0, {'product_id': rm.product_id.id}))
                    res['line_ids'] = lines
        return res

    @api.onchange('std_head_id')
    def _onchange_std_head_id(self):
        lines = []
        if self.std_head_id:
            for rm in self.std_head_id.rm_line_ids:
                if rm.product_id.tracking in ('lot', 'serial'):
                    for _ in range(int(rm.qty)):
                        lines.append((0, 0, {'product_id': rm.product_id.id}))
        self.line_ids = lines

    def action_start_assembly(self):
        """Open serial-entry form in the main window (full form view, not dialog)."""
        self.ensure_one()
        if not self.std_head_id:
            raise ValidationError(_('Please select a Conversion Standard first.'))
        wizard = self.env['slmo.assembly.touch.wizard'].create({
            'std_head_id': self.std_head_id.id,
            'state': 'enter_serials',
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Enter Serials'),
            'res_model': 'slmo.assembly.touch.wizard',
            'res_id': wizard.id,
            'view_mode': 'form',
            'view_id': self.env.ref('lot_serial_traceability.slmo_assembly_touch_wizard_form').id,
            'target': 'current',
            'context': self.env.context,
        }

    def action_done_assembly(self):
        self.ensure_one()
        expected = defaultdict(int)
        for rm in self.std_head_id.rm_line_ids:
            if rm.product_id.tracking in ('lot', 'serial'):
                expected[rm.product_id.id] += int(rm.qty)
        entered = defaultdict(int)
        for line in self.line_ids:
            if line.lot_id and line.product_id:
                entered[line.product_id.id] += 1
        for product_id, qty in expected.items():
            if entered[product_id] != qty:
                product = self.env['product.product'].browse(product_id)
                raise ValidationError(_(
                    'Product "%s": expected %s serial(s)/lot(s), got %s.'
                ) % (product.display_name, qty, entered[product_id]))
        raw_vals = [(0, 0, {
            'product_id': line.product_id.id,
            'lot_id': line.lot_id.id,
        }) for line in self.line_ids if line.lot_id]
        assembly = self.env['single.line.mo2.assembly'].create({
            'std_head_id': self.std_head_id.id,
            'body_lot_id': self.body_lot_id.id if self.body_lot_id else False,
            'raw_serial_line_ids': raw_vals,
            'state': 'assembled',
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'single.line.mo2.assembly',
            'res_id': assembly.id,
            'view_mode': 'form',
            'target': 'current',
        }


class SlmoAssemblyCreateWizardLine(models.TransientModel):
    _name = 'slmo.assembly.create.wizard.line'
    _description = 'Create Assembly Line'

    wizard_id = fields.Many2one('slmo.assembly.create.wizard', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Raw Material', required=True)
    lot_id = fields.Many2one(
        'stock.production.lot', 'Lot/Serial',
        domain="[('product_id', '=', product_id)]")

    @api.onchange('lot_id')
    def _onchange_lot_id(self):
        if not self.lot_id or not self.wizard_id or not self.wizard_id.std_head_id:
            return
        std = self.wizard_id.std_head_id
        allowed_ids = std.rm_line_ids.mapped('product_id').ids
        if self.product_id.id not in allowed_ids:
            return {'warning': {
                'title': _('Not in recipe'),
                'message': _('This product is not in the conversion standard recipe.'),
            }}
        expected = sum(
            int(line.qty) for line in std.rm_line_ids
            if line.product_id == self.product_id
        )
        same_product = self.wizard_id.line_ids.filtered(
            lambda l: l.product_id == self.product_id and l.lot_id
        )
        if len(same_product) > expected:
            return {'warning': {
                'title': _('Too many serials'),
                'message': _('Expected %s serial(s) for "%s".') % (
                    expected, self.product_id.display_name),
            }}
