from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.helper import validator
from datetime import datetime, timedelta


# Material Requisition parent table
class StockRequisitions(models.Model):
    _name = "requisition.requisition"
    _description = "Material Requisition Information"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"

    name = fields.Char(string='Material Requisition Name', required=True, copy=False, readonly=True,
                       states={'draft': [('readonly', False)]}, index=True, default=lambda self: _('New'))
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        # ('merge', 'Merged'),
        ('issued', 'Issued'),
        ('cancel', 'Cancelled'),
    ], string='Material Requisition Status', readonly=True, copy=False, index=True, tracking=3, default='draft')
    created_date = fields.Datetime(string='Created Date', required=True, readonly=True, index=True,
                                   states={'draft': [('readonly', False)]}, copy=False, default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string='Created By', index=True, tracking=2,
                              default=lambda self: self.env.user)
    requisition_line_ids = fields.One2many('requisition.product.line', 'requisition_id', string='Requisition Line',copy=True,
                                           states={'cancel': [('readonly', True)], 'confirm': [('readonly', True)]}, tracking=3)
    transfer_id = fields.Many2one('stock.picking', string="Internal Transfer", copy=False)
    transfer_ids = fields.Many2many('stock.picking', string="Internal Transfers", copy=False)
    po_ref_id = fields.Many2one('purchase.order', string="Purchase Order", copy=False)
    operation_types = fields.Many2one("stock.picking.type", string='Operation Types', related="user_id.operation_types",
                                      required=True, readonly=False)
    is_merged = fields.Boolean(default=False, string="Merged", copy=False, tracking=True)
    is_po_created = fields.Boolean(default=False, string="PO Created?", copy=False, tracking=True)
    is_issue_created = fields.Boolean(default=False, string="Issue Created?", copy=False, tracking=True)
    purchase_ref = fields.Char(string='Purchase Order', copy=False)
    project_name = fields.Char(string='Project Name', copy=False)
    requisition_merge_id = fields.Many2one('requisition.merge', string="Merge Requisition", tracking=True, copy=False)
    remarks = fields.Text(string='Remarks')
    requisition_date = fields.Date(string="Requisition Date", copy=False, default=fields.Date.context_today)

    # @api.model
    # def _purchase_request_enable_fun(self):
    #     common_rows = self.env['custom.common.settings'].search([('key', '=', 'pr_from_requisition')], limit=1)
    #     if common_rows.value == True:
    #         return True
    #     else:
    #         return False

    purchase_request_enable = fields.Boolean(default=False)
    po_request_id = fields.Many2one('purchase.request', copy=False)
    po_request_ids = fields.Many2many('purchase.request', copy=False)

    @api.model
    def default_get(self, fields):
        res = super(StockRequisitions, self).default_get(fields)
        common_rows = self.env['custom.common.settings'].search([('key', '=', 'pr_from_requisition')], limit=1)
        if common_rows.value:
            res.update({'purchase_request_enable': True})
        else:
            res.update({'purchase_request_enable': False})
        return res

    @api.model
    def _set_des_location_domain(self):
        if self.env.user.work_location_id:
            return [('id', '=', self.env.user.work_location_id.id)]
        else:
            return [('state', '=', 'done')]

    @api.model
    def _set_source_location_domain(self):
        if self.env.user.src_location_id:
            return [('id', '=', self.env.user.src_location_id.id)]
        else:
            return ['|', ('usage', '=', 'internal'), ('usage', '=', 'all')]

    source_location = fields.Many2one("stock.location", string='Source Location', domain=_set_source_location_domain, default=lambda self: self.env.user.src_location_id)
    destination_location = fields.Many2one("stock.location", string='Destination Location', domain=_set_des_location_domain, default=lambda self: self.env.user.work_location_id, required=1)

    @api.constrains('source_location', 'destination_location')
    def _check_duplicate_location(self):
        if not self.source_location and (self.state == 'approve' or self.state == 'issue'):
            raise AccessError(
                            _("Warning! Source Location is missing.")
                        )
        if self.source_location == self.destination_location:
            raise AccessError(
                            _("Warning! Source & Destination Location shouldn't be same.")
                        )

    @api.onchange('source_location')
    def _onchange_source_location(self):
        for rec in self.requisition_line_ids:
            available_qty = rec.product_id.with_context({'location': self.source_location.id}).qty_available
            rec.minimum_stock_qty = rec.product_id.product_tmpl_id.minimum_stock_qty
            rec.product_available_qty = available_qty
            demand_qty = rec.demand_qty
            gap_qty = available_qty - demand_qty
            actual_gap_qty = gap_qty - rec.minimum_stock_qty
            rec.gap_qty = actual_gap_qty

    def action_print(self):
        data = {
            'model': "requisition.requisition",
            'form': self.read()[0],
            'id': self.id,
        }
        return self.env.ref('requisition_management.stock_requisition_report_print').with_context(
            landscape=False).report_action(self, data=data)

    def name_get(self):
        for rec in self:
            if not rec.transfer_id.id:
                result = []
                if rec.env.context.get('custom_search', False):
                    # Only goes off when the custom_search is in the context values.
                    result.append((rec.id, "{} {}".format(rec.name, rec.address)))
                else:
                    result.append((rec.id, rec.name))
                return result
            else:
                rec.env.cr.execute(""" select * from stock_move_line where picking_id = %s """, [rec.transfer_id.id])
                reqList1 = rec.env.cr.dictfetchall()

                for data in reqList1:
                    rec.env.cr.execute(""" update requisition_product_line 
                    set issued_qty = %s, issued_date = %s 
                    where product_id = %s """, [data['qty_done'], data['create_date'], data['product_id']])

                result = []
                for record in rec:
                    if rec.env.context.get('custom_search', False):
                        # Only goes off when the custom_search is in the context values.
                        result.append((record.id, "{} {}".format(record.name, record.address)))
                    else:
                        result.append((record.id, record.name))
                return result

    def check_availability(self):
        for rec in self.requisition_line_ids:
            available_qty = rec.product_id.with_context({'location': self.source_location.id}).qty_available
            rec.product_available_qty = available_qty
            demand_qty = rec.demand_qty
            gap_qty = demand_qty - available_qty
            rec.gap_qty = gap_qty

    # state changing actions
    def action_confirm(self):
        for rec in self:
            if not self.operation_types:
                raise AccessError(
                    _("Warning! Operation Type Is Mandatory.")
                )
            if len(rec.requisition_line_ids) <= 0:
                raise AccessError(
                    _("Warning! You have to add at least one requisition line.")
                )
            else:
                rec.state = 'confirm'
                rec.name = self.env['ir.sequence'].get('requisition_code')

    def action_approve(self):
        # if not self.source_location:
        #     raise AccessError(
        #         _("Warning! Source Location is Mandatory.")
        #     )
        self.state = 'approve'

    def action_cancel_issue(self):
        for data in self.requisition_line_ids:
            data.issued_qty = 0
            data.pending_pr = 0
            data.is_issue_done = True
        self.is_issue_created = True
        self.state = 'issued'

    def action_issued(self):
        for rec in self.requisition_line_ids:
            if rec.product_available_qty < rec.issued_qty:
                raise UserError(_("Product stock out. Please Do Purchase Or Request for Product %s.") % rec.product_id.display_name)
        self.requisition_line_ids.issued_date = datetime.now()
        partner_id = self.user_id.partner_id.id
        operation_types = self.operation_types.id
        default_location_src_id = self.source_location.id
        default_location_dest_id = self.destination_location.id
        company_id = self.user_id.company_id.id
        issue_ids = [rec.id for rec in self.transfer_ids]

        # self.env.cr.execute(""" SELECT * FROM requisition_product_line where requisition_id = %s """, [self.id])
        # reqList = self.env['requisition.product.line'].search([('requisition_id', '=', self.id)], order='id')

        # if backdate allow for requisition ====
        date = datetime.today()
        key_val = self.env['custom.common.settings'].search([('key', '=', 'requisition_backdate_allowed')], limit=1)
        if key_val.value:
            if self.requisition_date:
                date = self.requisition_date

        # creating internal transfer
        mergeData = self.env['stock.picking'].create({
            'partner_id': partner_id,
            'state': 'draft',
            'location_dest_id': default_location_dest_id,
            'location_id': default_location_src_id,
            'picking_type_id': operation_types,
            'requisition_id': self.id,
            'date': date,
            'scheduled_date': date,
        })

        stockId = mergeData['id']
        any_issue = False
        for data in self.requisition_line_ids:
            if data.issued_qty > 0:
                any_issue = True
                self.env['stock.move'].create({
                    'name': 'Requisition Internal Transfer',
                    'picking_id': stockId,
                    'picking_type_id': operation_types,
                    'company_id': company_id,
                    'location_id': default_location_src_id,
                    'state': 'draft',
                    'location_dest_id': default_location_dest_id,
                    'product_id': data['product_id'].id,
                    'quantity_done': data['issued_qty'],
                    'product_uom_qty': data['issued_qty'],
                    'product_uom': data['product_uom'].id,
                    'partner_id': partner_id,
                    'date': date,
                })
                data.done_issued_qty += data.issued_qty
                data.issued_qty = data.demand_qty - data.done_issued_qty
                if data.demand_qty == data.done_issued_qty:
                    data.is_issue_done = True
            elif data.product_available_qty > data.issued_qty:
                data.issued_qty = data.demand_qty - data.done_issued_qty
        if key_val.value:
            mergeData.scheduled_date = date
        if not any_issue:
            raise ValidationError(_('Required Minimum one Product.'))
        issue_ids.append(stockId)
        self.transfer_ids = issue_ids

        if all(rec.is_issue_done for rec in self.requisition_line_ids):
            self.state = 'issued'
            self.is_issue_created = True

    def action_show_transfers(self):
        issue_obj = self.env['stock.picking'].search([('requisition_id', '=', self.id)])
        if not issue_obj:
            raise UserError(_('No Transfer Found.'))
        action_vals = {
            'name': _('Internal Transfers'),
            'domain': [('id', 'in', issue_obj.ids)],
            'res_model': 'stock.picking',
            'res_id': False,
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window'
        }
        return action_vals

    def action_cancel(self):
        self.state = 'cancel'

    def action_draft(self):
        orders = self.filtered(lambda s: s.state in ['cancel', 'confirm', 'approve', 'merge', 'issued', 'cancel'])
        return orders.write({
            'state': 'draft',
        })
    
    def action_create_po(self):
        po_type = self.env.context.get('po_type')
        all_po = False
        company_id = self.user_id.company_id.id
        default_vendor_obj = self.env['res.partner'].search([('default_vendor_flag', '=', 'true')], limit=1)
        if default_vendor_obj:
            vendorId = default_vendor_obj[0].id
        else:
            raise UserError(
                _("Warning! Required vendor settings!")
            )
        data_list = []
        for data in self.requisition_line_ids:
            if not data.po_ref_id and data.po == True:
                data_list.append(data.id)

        if len(data_list) < 1:
            all_po = True

        po_no = self.env['ir.sequence'].get('purchase.order')
        POData = self.env['purchase.order'].create({
            'name': po_no,
            'state': 'draft',
            'partner_id': vendorId,
            'requisition_id': self.id,
            'po_type': po_type,
            'project_name': self.project_name,
        })
        parentId = POData['id']
        create_date = POData['create_date']
        for data in self.requisition_line_ids:
            if all_po == True:
                if not data.po_ref_id and data.po != True:
                    price_unit = data.product_id.list_price
                    self.env['purchase.order.line'].create({
                        'order_id': parentId,
                        'company_id': company_id,
                        'product_id': data.product_id.id,
                        'name': 'Requisition Purchase Order',
                        'partner_id': vendorId,
                        'product_uom': data.product_uom.id,
                        'date_planned': create_date,
                        'product_qty': data.demand_qty,
                        'price_unit': price_unit
                    })
                    data.po = True
                    data.po_ref_id = parentId
                    self.is_po_created = True
                    if self.purchase_ref:
                        if POData.name not in self.purchase_ref:
                            ref = self.purchase_ref + "," + POData.name
                            self.purchase_ref = ref
                    else:
                        self.purchase_ref = POData.name
            elif not data.po_ref_id and data.po == True:
                price_unit = data.product_id.list_price
                self.env['purchase.order.line'].create({
                    'order_id': parentId,
                    'company_id': company_id,
                    'product_id': data.product_id.id,
                    'name': 'Requisition Purchase Order',
                    'partner_id': vendorId,
                    'product_uom': data.product_uom.id,
                    'date_planned': create_date,
                    'product_qty': data.demand_qty,
                    'price_unit': price_unit
                })
                data.po = True
                data.po_ref_id = parentId
                # print(POData)
                if self.purchase_ref:
                    if POData.name not in self.purchase_ref:
                        ref = self.purchase_ref + "," + POData.name
                        self.purchase_ref = ref
                else:
                    self.purchase_ref = POData.name

        # state change
        po_list = []
        for data in self.requisition_line_ids:
            if data.po == False:
                po_list.append(data.id)
        if len(po_list) == 0:
            self.is_po_created = True
        # self.po_ref_id = parentId

    def action_purchase_request(self):
        any_pr = False
        if not self.po_request_id:
            PORObj = self.env['purchase.request'].create({
                'name': self.env['ir.sequence'].get('pr_code'),
                'state': 'draft',
                'requisition_id': self.id,
            })
            parentId = PORObj['id']
            for data in self.requisition_line_ids:
                if data.pending_pr > 0:
                    any_pr = True
                    self.env['purchase.request.line'].create({
                        'po_request_id': parentId,
                        'product_id': data.product_id.id,
                        'product_uom': data.product_uom.id,
                        'product_available_qty': data.product_available_qty,
                        'minimum_stock_qty': data.minimum_stock_qty,
                        'demand_qty': data.pending_pr,
                        'po_qty': data.pending_pr,
                    })
                    data.done_pr += data.pending_pr
                    data.pending_pr = data.demand_qty - data.done_pr
                    if data.demand_qty == data.done_pr:
                        data.is_pr_done = True
                elif data.product_available_qty > data.done_pr:
                    data.pending_pr = data.demand_qty - data.done_pr
        else:
            pro_ids = [rec.product_id.id for rec in self.po_request_id.request_line_ids]
            for rec in self.po_request_id.request_line_ids:
                for data in self.requisition_line_ids:
                    if data.pending_pr > 0:
                        any_pr = True
                        if rec.product_id == data.product_id:
                            rec.demand_qty += data.pending_pr
                            rec.po_qty = rec.demand_qty - rec.done_qty
                            if rec.demand_qty != rec.done_qty:
                                rec.is_done = False
                            data.done_pr += data.pending_pr
                            data.pending_pr = data.demand_qty - data.done_pr
                            if data.demand_qty == data.done_pr:
                                data.is_pr_done = True
                        else:
                            if data.product_id.id not in pro_ids:
                                self.env['purchase.request.line'].create({
                                    'po_request_id': self.po_request_id.id,
                                    'product_id': data.product_id.id,
                                    'product_uom': data.product_uom.id,
                                    'product_available_qty': data.product_available_qty,
                                    'minimum_stock_qty': data.minimum_stock_qty,
                                    'demand_qty': data.pending_pr,
                                    'po_qty': data.pending_pr,
                                })
                                pro_ids.append(data.product_id.id)
                                data.done_pr += data.pending_pr
                                data.pending_pr = data.demand_qty - data.done_pr
                                if data.demand_qty == data.done_pr:
                                    data.is_pr_done = True
                    elif data.product_available_qty > data.done_pr:
                        data.pending_pr = data.demand_qty - data.done_pr
        if not any_pr:
            raise ValidationError(_('Required Minimum one Product.'))
        if not self.po_request_id:
            self.po_request_id = parentId

        if all(rec.is_pr_done for rec in self.requisition_line_ids):
            self.is_po_created = True


# Material Requisition child table
class StockRequisitionProductLine(models.Model):
    _name = "requisition.product.line"
    _description = "Requisition Line Information"

    requisition_id = fields.Many2one('requisition.requisition', ondelete='cascade', required=True)
    sequence = fields.Integer(index=True, help="Gives the sequence no.", default=1)
    requisition_merge_id = fields.Many2one('requisition.merge.line', tracking=True)
    remarks = fields.Text(string='Remarks')
    issued_date = fields.Datetime(string='Issued Date', readonly=True, copy=False)
    issued_qty = fields.Float(string='Pending Issue Qty.', copy=False, tracking=True)
    done_issued_qty = fields.Float(string='Done Issued Qty.', copy=False, tracking=True)
    done_pr = fields.Float(string='Done PR Qty.', copy=False, tracking=True)
    pending_pr = fields.Float(string='Pending PR Qty.', copy=False, tracking=True)
    issuer_remarks = fields.Char(string='Issuer Remarks', copy=False, tracking=True)
    is_issue_done = fields.Boolean(default=False, copy=False)
    is_pr_done = fields.Boolean(default=False, copy=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        # ('merge', 'Merged'),
        ('issued', 'Issued'),
        ('cancel', 'Cancelled'),
    ], related='requisition_id.state', string='Material Requisition Status', readonly=True, copy=False, store=True,
        default='draft')
    demand_qty = fields.Float(string='Demand Qty.', default=0.0, help='Product Demand Quantity', required=True, tracking=True)
    gap_qty = fields.Float(string='Gap Qty', copy=True)
    demand_date = fields.Datetime(string='Demand Date', help='Product Demand Date', required=True, default=lambda self: datetime.now() + timedelta(days=1))

    def _get_products(self):
        if self.env.context.get('is_saleable'):
            return [('sale_ok', '=', True), ('state', '=', 'approve')]
        elif not self.env.context.get('is_saleable'):
            return [('sale_ok', '=', False), ('state', '=', 'approve')]
        else:
            return []

    product_id = fields.Many2one('product.product', string='Product', required=True, domain=_get_products)
    product_uom = fields.Many2one('uom.uom', string='UoM', related='product_id.uom_id', readonly=True,
                                  domain="[('category_id', '=', product_uom_category_id)]", store=True)
    product_available_qty = fields.Float(string='Available Qty', readonly=True, store=True)
    minimum_stock_qty = fields.Float(string='Minimum stock Qty', readonly=True, store=True)
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id', readonly=True, store=True)
    user_id = fields.Many2one('res.users', string='Demand User', index=True, tracking=2,
                              default=lambda self: self.env.user, required=True)
    po = fields.Boolean(default=False, string="PO", copy=False)
    po_ref_id = fields.Many2one('purchase.order', string="Purchase Order", copy=False)

    _sql_constraints = [('non_zero_demand_qty', 'CHECK(demand_qty>0.00)',
                         'Warning! Demand quantity must be greater than zero.')]

    @api.constrains('product_id')
    def _check_unique_constraint(self):
        """ Check unique name """
        for rec in self:
            msg = "%s" % rec.product_id.display_name
            envobj = self.env['requisition.product.line']
            conditionlist = [('requisition_id', '=', rec.requisition_id.id), ('product_id', '=', rec.product_id.id)]

            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    @api.onchange('product_id', 'demand_qty')
    def _onchange_product_id_date_account_id(self):
        # product = self.env['product.product'].browse(self.product_id.id)
        available_qty = self.product_id.with_context({'location': self.requisition_id.source_location.id}).qty_available
        self.product_available_qty = available_qty
        self.minimum_stock_qty = self.product_id.product_tmpl_id.minimum_stock_qty

        # available_qty = self.product_available_qty
        if self.demand_qty:
            demand_qty = self.demand_qty
            self.pending_pr = self.demand_qty
            gap_qty = available_qty - demand_qty
            actual_gap_qty = gap_qty - self.minimum_stock_qty
            # if gap_qty < 0:
            #     gap_qty = 0
            self.gap_qty = actual_gap_qty

    @api.constrains('demand_date', 'requisition_id.created_date')
    def _constrains_date_check(self):
        for rec in self:
            if rec.demand_date < rec.requisition_id.created_date:
                raise ValidationError(_('Demand date cannot be lesser than the created date.'))

    @api.onchange('issued_qty', 'pending_pr')
    def _onchange_pr_issue_qty(self):
        if self.issued_qty:
            if self.demand_qty - self.done_issued_qty < self.issued_qty:
                raise UserError(_("Warning! Issue Qty can't be greater than Demand and Done Qty."))
            if self.issued_qty < 0:
                raise UserError(_("Warning! Qty must be positive."))
        if self.pending_pr:
            if self.demand_qty - self.done_pr < self.pending_pr:
                raise UserError(_("Warning! PR Qty can't be greater than Demand and Done Qty."))
            if self.pending_pr < 0:
                raise UserError(_("Warning! Qty must be positive."))

    @api.constrains('issued_qty', 'pending_pr')
    def _constrains_check_qty(self):
        for rec in self:
            if rec.demand_qty - rec.done_issued_qty < rec.issued_qty:
                raise UserError(_("Warning! Issue Qty can't be greater than Demand Qty."))
            if rec.demand_qty < 0:
                raise ValidationError(_('Qty can not be negative.'))
            if rec.demand_qty - rec.done_pr < rec.pending_pr:
                raise UserError(_("Warning! PR Qty can't be greater than Demand Qty."))
            if rec.pending_pr < 0:
                raise ValidationError(_('Qty can not be negative.'))


class StockPickingInherit(models.Model):
    _inherit = 'stock.picking'
    _description = "Material Requisition for Internal Transfer"

    requisition_id = fields.Many2one('requisition.requisition', string="Material Requisition")


# class StockRequisitionPrintReport(models.AbstractModel):
#     _name = 'report.requisition_management.stock_requisition_report_id'
#     _description = 'Material Requisition Report'
#
#     @api.model
#     def get_report_values(self, docids, data=None):
#         print('docids.........................', docids)
#         docargs = {
#             'doc_ids': docids,
#             'doc_model': "requisition.requisition",
#             'docs': self.env['requisition.requisition'].browse(docids),
#         }
#         return docargs
