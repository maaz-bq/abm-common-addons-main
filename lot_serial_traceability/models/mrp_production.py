# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, models


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def action_assembly_serial_validation(self):
        """Open Assembly with Serial Validation wizard."""
        self.ensure_one()
        return {
            'name': 'Assembly with Serial Validation',
            'type': 'ir.actions.act_window',
            'res_model': 'assembly.serial.validation.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'default_production_id': self.id},
        }

    def button_mark_done(self):
        res = super(MrpProduction, self).button_mark_done()
        for production in self:
            production._create_assembly_traceability()
        return res

    def _create_assembly_traceability(self):
        """Create assembly.traceability from move lines when production is done."""
        self.ensure_one()
        if self.state != 'done':
            return
        # Avoid duplicates
        if self.env['assembly.traceability'].search([('production_id', '=', self.id)], limit=1):
            return
        main_finished = self.move_finished_ids.filtered(
            lambda m: m.product_id == self.product_id and m.state == 'done'
        )
        finished_lines = main_finished.mapped('move_line_ids').filtered(lambda ml: ml.lot_id)
        raw_lines = self.move_raw_ids.mapped('move_line_ids').filtered(lambda ml: ml.lot_id and ml.qty_done > 0)
        # One traceability record per finished lot (serial)
        bom = self.bom_id
        body_component = bom.body_component_id if bom else None
        for fin_ml in finished_lines:
            # Raw lots consumed for this finished lot (from traceability link)
            consumed = fin_ml.consume_line_ids.mapped('lot_id') if fin_ml.consume_line_ids else raw_lines.mapped('lot_id')
            body_lot = None
            if body_component and consumed:
                body_lot = consumed.filtered(lambda l: l.product_id == body_component)[:1]
            self.env['assembly.traceability'].create({
                'production_id': self.id,
                'company_id': self.company_id.id,
                'state': 'done',
                'body_lot_id': body_lot.id if body_lot else False,
                'finished_lot_id': fin_ml.lot_id.id,
                'raw_lot_line_ids': [(0, 0, {'lot_id': lot.id}) for lot in consumed],
            })
