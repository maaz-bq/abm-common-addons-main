from odoo import models, fields, api,_
from odoo.exceptions import AccessError, UserError, ValidationError


class InheritedStockPickingCustomMO(models.Model):
    _inherit = 'stock.picking'
    _order = 'id desc'

    is_mrp = fields.Boolean(related='requisition_id.is_mrp', store=True)
    mo_service_transfer_type = fields.Selection([
        ('service', 'Service'),
        ('wh', 'WH'),
        ('mo', 'MO')
    ], string='MO Type', copy=False)
    purchase_id = fields.Many2one("purchase.order", store=True)

    def get_mo_stock_transfer_by_location(self):
        # picking_obj = self.env['stock.picking'].sudo().search(
        #     [('location_dest_id', '=', self.env.user.src_location_id.id), ('is_mrp', '=', True)]).ids
        # context = {'search_default_state': 'confirm'}
        # domain = [('location_id', '=', self.env.user.work_location_id.id), '|', ('is_mrp', '=', True), ('mo_service_transfer_type', '=', 'wh')]
        domain = [('location_id', '=', self.env.user.work_location_id.id)]
        action_vals = {
            'name': _('Material Internal Transfer'),
            'domain': domain,
            'res_model': 'stock.picking',
            'view_mode': 'tree,form',
            'context': {
                'context': self.env.context,
                'default_mo_service_transfer_type': 'wh'
            },
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals

    def get_mo_stock_receive_by_location(self):
        # picking_obj = self.env['stock.picking'].sudo().search(
        #     [('location_id', '=', self.env.user.work_location_id.id), ('is_mrp', '=', True)]).ids
        # context = {'search_default_state': 'confirm'}
        # domain = [('location_dest_id', '=', self.env.user.work_location_id.id), ('is_mrp', '=', True)]
        domain = [('location_dest_id', '=', self.env.user.work_location_id.id)]
        action_vals = {
            'name': _('Material Receive'),
            'domain': domain,
            'res_model': 'stock.picking',
            'view_mode': 'tree,form',
            'context': {
                'context': self.env.context,
                'create': False,
            },
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals
