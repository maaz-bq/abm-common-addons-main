# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class TraceabilityBySerialWizard(models.TransientModel):
    _name = 'traceability.by.serial.wizard'
    _description = 'Traceability by Serial/Lot'

    serial_lot_name = fields.Char('Serial/Lot Number', required=True)

    def action_search(self):
        self.ensure_one()
        name = (self.serial_lot_name or '').strip()
        if not name:
            return {}
        lot = self.env['stock.production.lot'].search([
            ('name', 'ilike', name),
            ('company_id', '=', self.env.company.id),
        ], limit=1)
        if not lot:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Not found',
                    'message': 'No lot/serial found with that number.',
                    'type': 'warning',
                    'sticky': False,
                },
            }
        # Open traceability: prefer our assembly.traceability if exists
        trace = self.env['assembly.traceability'].search([
            '|', '|',
            ('body_lot_id', '=', lot.id),
            ('finished_lot_id', '=', lot.id),
            ('raw_lot_line_ids.lot_id', '=', lot.id),
        ], limit=1)
        if trace:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Traceability',
                'res_model': 'assembly.traceability',
                'res_id': trace.id,
                'view_mode': 'form',
                'target': 'current',
            }
        # Else open lot form (user can see quants and moves from there)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Lot/Serial',
            'res_model': 'stock.production.lot',
            'res_id': lot.id,
            'view_mode': 'form',
            'target': 'current',
        }
