from odoo import models, fields, api,_
from odoo.exceptions import UserError


class InheritedRequisitionCustomMRP(models.Model):
    _inherit = 'requisition.requisition'

    is_mrp = fields.Boolean(default=False, string="MO Created?", copy=False)
    mrp_ref_id = fields.Many2one('mrp.production', string="Manufacturing Order", copy=False, ondelete="set null")

    # new ===
    # mo_material_request_id = fields.Many2one('mo.material.requests', string="MO Material Request", copy=False)
    requisition_service_type = fields.Selection([
        ('service', 'Service'),
        ('wh', 'WH'),
        ('mo', 'MO')
    ], string='MO Type', copy=False)

    def get_mo_requisition_by_user_location(self):
        domain = [('requisition_service_type', '=', 'mo'),'|',('destination_location', '=', self.env.user.work_location_id.id), ('source_location', '=', self.env.user.work_location_id.id)]
        action_vals = {
            'name': _('Material Requisition'),
            'domain': domain,
            'res_model': 'requisition.requisition',
            'view_mode': 'tree,form',
            'context': {
                'context': self.env.context,
                'default_is_mrp': True,
                'default_requisition_service_type': 'mo'
            },
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals