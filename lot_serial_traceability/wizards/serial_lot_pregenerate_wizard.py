# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SerialLotPregenerateWizard(models.TransientModel):
    _name = 'serial.lot.pregenerate.wizard'
    _description = 'Generate Serials/Lots'

    product_id = fields.Many2one(
        'product.product', 'Product',
        required=True,
        domain="[('type', 'in', ['product', 'consu']), ('tracking', 'in', ['lot', 'serial'])]")
    quantity = fields.Integer('Quantity', required=True, default=1)
    rule_id = fields.Many2one(
        'serial.lot.rule', 'Serial/Lot Rule',
        help='Leave empty to use product default rule or default sequence.')

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id and self.product_id.serial_lot_rule_id:
            self.rule_id = self.product_id.serial_lot_rule_id

    def action_generate(self):
        self.ensure_one()
        if self.quantity <= 0:
            raise UserError(_('Quantity must be positive.'))
        product = self.product_id
        company = self.env.company
        rule = self.rule_id or product.serial_lot_rule_id or product.lot_sequence_id
        created = self.env['stock.production.lot']
        for _i in range(self.quantity):
            if rule:
                name = rule.next_by_id()
            else:
                name = self.env['ir.sequence'].next_by_code('stock.lot.serial')
                if not name:
                    name = self.env['ir.sequence'].sudo().search(
                        [('code', '=', 'stock.lot.serial')], limit=1
                    ).get_next_char(1)
            if not name:
                raise UserError(_('No sequence configured for lot/serial. Create one or use a rule with a sequence.'))
            lot = self.env['stock.production.lot'].create({
                'name': name,
                'product_id': product.id,
                'company_id': company.id,
                'linked_with_stock': False,
            })
            created |= lot
        message = _('Created %s serial(s)/lot(s): %s') % (
            len(created),
            ', '.join(created.mapped('name'))[:200] + ('...' if len(created) > 10 else '')
        )
        return {
            'type': 'ir.actions.act_window',
            'name': _('Generated Serials/Lots'),
            'res_model': 'stock.production.lot',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', created.ids)],
            'context': {'create': False},
        }
