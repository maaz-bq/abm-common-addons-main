# -*- coding: utf-8 -*-
# Wizard to enter finished product serial when setting assembly to QC Checked.

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class SlmoAssemblyQcWizard(models.TransientModel):
    _name = 'slmo.assembly.qc.wizard'
    _description = 'QC Checked - Enter Serial'

    assembly_id = fields.Many2one(
        'single.line.mo2.assembly',
        string='Assembly',
        required=True,
        readonly=True,
        ondelete='cascade',
    )
    product_id = fields.Many2one(
        'product.product',
        related='assembly_id.product_id',
        readonly=True,
    )
    serial_number = fields.Char(
        'Finished Product Serial Number',
        required=True,
    )

    def action_confirm(self):
        self.ensure_one()
        if not self.assembly_id or self.assembly_id.state != 'assembled':
            raise UserError(_('Assembly is not in Assembled state.'))
        name = (self.serial_number or '').strip()
        if not name:
            raise ValidationError(_('Please enter the finished product serial number.'))
        product = self.assembly_id.product_id
        lot_obj = self.env['stock.production.lot'].sudo()
        lot = lot_obj.search([
            ('name', '=', name),
            ('product_id', '=', product.id),
        ], limit=1)
        if not lot:
            lot = lot_obj.create({'name': name, 'product_id': product.id})
        self.assembly_id.write({
            'finished_lot_id': lot.id,
            'state': 'qc_checked',
        })
        return {'type': 'ir.actions.act_window_close'}
