from odoo import models, fields, api,_
from odoo.addons.helper import validator
from odoo.exceptions import UserError


class ProductTemplateInherit(models.Model):
    _inherit = "product.template"

    def _compute_requisition_count(self):
        all_req = self.env['requisition.product.line'].search([('product_id.product_tmpl_id', '=', self.id)])
        demand_qty = 0
        for rec in all_req:
            demand_qty += rec.demand_qty
        total_count = demand_qty
        self.requisition_count = total_count

    requisition_count = fields.Integer(compute='_compute_requisition_count', string='Courier Count')

    def action_get_product_requisitions(self):
        all_req_line = self.env['requisition.product.line'].search([('product_id.product_tmpl_id', '=', self.id)]).requisition_id
        req_ids = []
        for rec in all_req_line:
            req_ids.append(rec.id)
        if not req_ids:
            raise UserError(_('No Requisition Found.'))
        action_vals = {
            'name': _('Material Requisition'),
            'domain': [('id', 'in', req_ids)],
            'res_model': 'requisition.requisition',
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals


class ProductProductInherit(models.Model):
    _inherit = "product.product"

    def action_get_product_requisitions(self):
        all_req_line = self.env['requisition.product.line'].search([('product_id', '=', self.id)]).requisition_id
        req_ids = []
        for rec in all_req_line:
            req_ids.append(rec.id)
        if not req_ids:
            raise UserError(_('No Requisition Found.'))
        action_vals = {
            'name': _('Material Requisition'),
            'domain': [('id', 'in', req_ids)],
            'res_model': 'requisition.requisition',
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals