from odoo import models, fields, api


class PurchaseOrderInheritRequisition(models.Model):
    _inherit = 'purchase.order'
    _description = "Material Requisition for Purchase order"

    requisition_merge_id = fields.Many2one('requisition.merge', string="Merged Material Requisition")
    requisition_id = fields.Many2one('requisition.requisition', string="Material Requisition", copy=False)
    po_request_id = fields.Many2one('purchase.request', string="Purchase Request", copy=False)
    project_name = fields.Char(string='Project Name', copy=False)

    # @api.onchange('partner_id')
    # def onchange_partner_id(self):
    #     super(PurchaseOrderInheritRequisition, self).onchange_partner_id()
    #     if self.purchase_referal:
    #         for rec in self:
    #             return {'domain': {'partner_id': [('id', '=', rec.purchase_referal.vendor_line_ids.vendor_id.ids)]}, 'value': {'partner_id': self.partner_id.id if self.partner_id else False}}
