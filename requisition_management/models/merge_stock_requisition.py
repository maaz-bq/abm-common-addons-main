from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError


class MergeStockRequisitions(models.Model):
    _name = "requisition.merge"
    _description = "Merge Material Requisition Information"

    name = fields.Char(string='Merge Material Requisition Name', required=True, copy=False, readonly=True,
                       states={'draft': [('readonly', False)]}, index=True, default=lambda self: _('New'))
    state = fields.Selection([
        ('draft', 'Draft'),
        ('partially_done', 'Partially Done'),
        ('done', 'Done')
    ], string='Status', readonly=True, copy=False, default='draft')

    created_date = fields.Datetime(string='Created Date', required=True, readonly=True, index=True,
                                   states={'draft': [('readonly', False)]}, copy=False, default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string='Created By', index=True, tracking=2,
                              default=lambda self: self.env.user)
    requisition_merge_line_ids = fields.One2many('requisition.merge.line', 'merge_requisition_id',
                                                 string='Merge Material Requisition Line',
                                                 states={'cancel': [('readonly', True)],
                                                         'confirm': [('readonly', True)]},
                                                 copy=True, auto_join=True)
    po_id = fields.Many2one('purchase.order', string="Purchase Order")
    po_button_enable = fields.Boolean(default=True, string="PO")
    project_name = fields.Char(string='Project Name', copy=False)

    def create_po(self):
        po_type = self.env.context.get('po_type')
        trueChecker = []
        for data in self.requisition_merge_line_ids:
            if data.po_ref_id.id == False and data.po == True:
                trueChecker.append(data.po)

        if len(trueChecker) < 1:
            raise AccessError(
                _("Warning! You have to choose at least one new item to create PO.")
            )
        company_id = self.user_id.company_id.id

        default_vendor_obj = self.env['res.partner'].search([('default_vendor_flag', '=', 'true')], limit=1)
        if default_vendor_obj:
            vendorId = default_vendor_obj[0].id
        else:
            raise UserError(
                _("Warning! Required vendor settings!.")
            )

        po_no = self.env['ir.sequence'].get('purchase.order')
        mergeData = self.env['purchase.order'].create({
            'name': po_no,
            'state': 'draft',
            'partner_id': vendorId,
            'requisition_merge_id': self.id,
            'po_type': po_type,
            'project_name': self.project_name
        })

        mergeParentId = mergeData['id']
        create_date = mergeData['create_date']

        for data in self.requisition_merge_line_ids:
            if data.po_ref_id.id == False and data.po == True:
                price_unit = data.product_id.list_price
                self.env['purchase.order.line'].create({
                    'order_id': mergeParentId,
                    'company_id': company_id,
                    'product_id': data.product_id.id,
                    'name': 'Requisition Purchase Order',
                    'partner_id': vendorId,
                    'product_uom': data.product_uom.id,
                    'date_planned': create_date,
                    'product_qty': data.acc_demand_qty,
                    'price_unit': price_unit
                })

        for data in self.requisition_merge_line_ids:
            if data.po_ref_id.id == False and data.po == True:
                query = """ UPDATE requisition_merge_line SET po_ref_id = %s, merge_state = 'done' WHERE id = %s """
                self.env.cr.execute(query, [mergeParentId, data.id])

        # button hide
        result = []
        self.env.cr.execute(""" SELECT * FROM requisition_merge_line where merge_requisition_id = %s """, [self.id])
        dataList = self.env.cr.dictfetchall()
        poTrueChcker = []
        for data in dataList:
            if data['po_ref_id'] == None:
                poTrueChcker.append(data['id'])

        if len(poTrueChcker) == 0:
            self['po_button_enable'] = False
            self['state'] = 'done'
            return result
        else:
            self['state'] = 'partially_done'
            return result


class MergeStockRequisitionLine(models.Model):
    _name = "requisition.merge.line"
    _description = "Material Requisition Product Merge Line Information"

    merge_requisition_id = fields.Many2one('requisition.merge', ondelete='cascade')
    requisition_line_ids = fields.Many2many('requisition.requisition', string='Requisition')
    requisition_line_id = fields.Many2one('requisition.product.line')
    product_id = fields.Many2one('product.product', string='Product')
    product_uom = fields.Many2one('uom.uom', string='UoM', related='product_id.uom_id', readonly=True,
                                  domain="[('category_id', '=', product_uom_category_id)]", store=True)
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id', readonly=True, store=True)
    remarks = fields.Text(string='Issuer Remarks')
    acc_demand_qty = fields.Float(string='Accumulated Demand Qty.', default=0.0)
    available_qty = fields.Float(string='Available Qty.')
    gap_qty = fields.Float(string='Gap Qty.')
    po = fields.Boolean(default=False, required=True, string="PO", copy=False)
    po_ref_id = fields.Many2one('purchase.order', string="Purchase Order", copy=False)
    # state = fields.Selection([
    #     ('draft', 'Draft'),
    #     ('done', 'Done'),
    #     ('confirm', 'Confirmed'),
    #     ('approve', 'Approved'),
    #     ('issued', 'Issued'),
    #     ('cancel', 'Cancelled'),
    # ], related='merge_requisition_id.state', string='Merge Material Requisition Status', default='draft', readonly=True,
    #     copy=False, store=True)

    merge_state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
    ], string='Status', default='draft', readonly=True, copy=False, store=True)

    _sql_constraints = [('non_zero_acc_demand_qty', 'CHECK(acc_demand_qty>0.00)',
                         'Warning! Accumulated demand quantity must be greater than zero.')]


class StockPickingInherit(models.Model):
    _inherit = 'stock.picking'
    _description = "Merge Material Requisition for Internal Transfer"

    requisition_id = fields.Many2one('requisition.requisition', string="Material Requisition")
