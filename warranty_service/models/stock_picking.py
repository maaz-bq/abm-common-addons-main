# -*- coding: utf-8 -*-

from odoo import fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    warranty_push_log_ids = fields.One2many(
        'warranty.push.log', 'picking_id', string='Warranty Push Logs',
    )
    warranty_push_log_count = fields.Integer(
        compute='_compute_warranty_push_log_count',
    )

    def _compute_warranty_push_log_count(self):
        for picking in self:
            picking.warranty_push_log_count = len(picking.warranty_push_log_ids)

    def _is_warranty_customer_delivery(self):
        self.ensure_one()
        if self.state != 'done':
            return False
        if self.picking_type_code != 'outgoing':
            return False
        if self.location_dest_id.usage != 'customer':
            return False
        if not self.sale_id:
            return False
        return True

    def _is_warranty_customer_return(self):
        self.ensure_one()
        if self.state != 'done':
            return False
        if self.location_id.usage == 'customer':
            return True
        for move in self.move_lines:
            origin = move.origin_returned_move_id
            if origin and origin.location_dest_id.usage == 'customer':
                return True
        return False

    def action_view_warranty_push_logs(self):
        self.ensure_one()
        action = self.env.ref('warranty_service.action_warranty_push_log').read()[0]
        action['domain'] = [('picking_id', '=', self.id)]
        action['context'] = dict(self.env.context, default_picking_id=self.id)
        return action

    def _job_push_warranty_to_hrms(self, event_type):
        """queue_job entry point: one job per picking, serial payloads already stored on logs."""
        service = self.env['warranty.hrms.service']
        for picking in self:
            service._execute_picking_push(picking, event_type)

    def action_done(self):
        res = super(StockPicking, self).action_done()
        service = self.env['warranty.hrms.service']
        for picking in self:
            if picking._is_warranty_customer_delivery():
                service.process_delivery_picking(picking)
            elif picking._is_warranty_customer_return():
                service.process_return_picking(picking)
        return res
