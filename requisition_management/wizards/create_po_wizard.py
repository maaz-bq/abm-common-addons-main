from odoo import exceptions,fields, models, _, api
from odoo.exceptions import UserError
from odoo.addons.helper import validator
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Many2one


class PurchaseCreationWizard(models.TransientModel):
    _name = "purchase.creation.wizard"
    _description = "purchase.creation.wizard"

    pr_id = fields.Many2one('purchase.request', string='PR Reference')
    partner_id = fields.Many2one('res.partner', 'Vendor', domain="[('supplier_rank','>', 0)]")
    purchase_referal = fields.Many2one('res.users', 'Purchase Referal', domain=[('is_purchaser', '=', True)], default=lambda self: self.env.user.id)
    vendor_type = fields.Selection([
        ('local', 'LOCAL'),
        ('foreign', 'FOREIGN')
    ], string='PO Type', copy=False)

    @api.model
    def default_get(self, fields):
        res = super(PurchaseCreationWizard, self).default_get(fields)
        pr_id = self.env.context.get('pr_id')
        res['pr_id'] = pr_id
        return res

    @api.onchange('purchase_referal')
    def _get_vendor(self):
        for rec in self:
            return {'domain': {'partner_id': [('supplier_rank', '>', '0'),
                                              ('id', '=', rec.purchase_referal.vendor_line_ids.vendor_id.ids)]},
                    'value': {'partner_id': False}}

    def action_create_po(self):
        po_no = self.env['ir.sequence'].get('purchase.order')
        POData = self.env['purchase.order'].create({
            'name': po_no,
            'state': 'draft',
            'partner_id': self.partner_id.id,
            'po_request_id': self.pr_id.id,
            'requisition_id': self.pr_id.requisition_id.id,
            'po_type': self.vendor_type,
            'project_name': self.pr_id.requisition_id.project_name,
            'purchase_referal': self.purchase_referal.id,
        })
        parentId = POData['id']
        create_date = POData['create_date']
        any_po = False
        for data in self.pr_id.request_line_ids:
            po_ids = [rec.id for rec in data.po_ref_ids]
            if data.po_qty > 0:
                any_po = True
                price_unit = data.product_id.list_price
                self.env['purchase.order.line'].create({
                    'order_id': parentId,
                    'product_id': data.product_id.id,
                    'name': data.product_id.display_name,
                    'partner_id': self.partner_id.id,
                    'product_uom': data.product_uom.id,
                    'date_planned': create_date,
                    'product_qty': data.po_qty,
                    'price_unit': price_unit
                })
                po_ids.append(parentId)
                data.po_ref_ids = po_ids
                data.done_qty += data.po_qty
                data.po_qty = data.demand_qty - data.done_qty
                if data.demand_qty == data.done_qty:
                    data.is_done = True
            else:
                data.po_qty = data.demand_qty - data.done_qty

        if not any_po:
            raise ValidationError(_('Required Minimum one Product.'))
