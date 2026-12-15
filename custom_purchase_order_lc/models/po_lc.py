from odoo import models, fields, api,_
from odoo.addons.helper import validator
from odoo.exceptions import UserError
import datetime


class PurchaseOrderLC(models.Model):
    _name = "purchase.order.lc"
    _description = "Purchase Order LC"
    _order = "id desc"
    _rec_name = "lc_no"

    po_id = fields.Many2one('purchase.order', string="Purchase Order", copy=False, domain="[('po_type', '=', 'foreign'),('po_lc_id', '=', False)]")
    vendor_id = fields.Many2one('res.partner', related='po_id.partner_id', string="Vendor")
    lc_no = fields.Char(string="LC No.")
    po_no = fields.Char(string="PO No.")
    item_name = fields.Char(string="Item Name")
    bank_id = fields.Many2one('cheque.book.bank')
    bank_branch_id = fields.Many2one('cheque.book.bank.branch', domain="[('bank_id', '=', bank_id)]")
    lc_opening_date = fields.Date(string="Opening Date", default=datetime.datetime.now())
    lc_payment_date = fields.Date(string="LC Payment Date")
    shipment_eta_date = fields.Date(string="Shipment ETA Date")
    shipment_delivery_date = fields.Date(string="Shipment Delivery Date")
    shipment_eta_remarks = fields.Text(string="Shipment ETA Remarks")
    shipment_delivery_remarks = fields.Text(string="Shipment Delivery Remarks")
    po_date = fields.Date(string="PO Date")
    date_order = fields.Datetime(string="PO Date", related='po_id.date_order', store=True)
    lc_value = fields.Float(string="LC Value")
    po_value = fields.Float(string="PO Value")
    amount_total = fields.Monetary(string="PO Value", related='po_id.amount_total', store=True)
    lc_margin = fields.Float(string="LC Margin")
    payable_amount = fields.Float(string="Payable Amount")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('approve', 'Approve'),
        ('done', 'Done'),
        ('cancel', 'Cancel')
    ], string='State', copy=False, default='draft')
    original_lc_file = fields.Binary(string='Original LC File', attachment=True)
    original_lc_name = fields.Char("File Name")
    vendor_po_file = fields.Binary(string='Vendor PO File', attachment=True)
    vendor_po_name = fields.Char("File Name")
    bank_related_file = fields.Binary(string='Bank Related File', attachment=True)
    bank_related_name = fields.Char("File Name")
    other_documents_file = fields.Binary(string='Other Documents', attachment=True)
    other_documents_name = fields.Char("File Name")
    currency_id = fields.Many2one('res.currency',string='Currency')
    lc_line_ids = fields.One2many('purchase.order.lc.line', 'head_id', string='Material Shipment', copy=False)
    
    lc_line_shipment_ids = fields.One2many('purchase.order.lc.line.shipment', 'head_id', string='LC Shipment', copy=False)
    lc_line_arrival_ids = fields.One2many('purchase.order.lc.line.arrival', 'head_id', string='LC Arrival', copy=False)
    lc_line_received_ids = fields.One2many('purchase.order.lc.line.received', 'head_id', string='LC Received', copy=False)
    
    shipment_state = fields.Selection([
        ('pending', 'Pending'),
        ('partial', 'Partially Done'),
        ('full', 'Fully Done')
    ], string='Shipment State', copy=False, default='pending')
    arrival_state = fields.Selection([
        ('pending', 'Pending'),
        ('partial', 'Partially Done'),
        ('full', 'Fully Done')
    ], string='Arrival State', copy=False, default='pending')
    received_state = fields.Selection([
        ('pending', 'Pending'),
        ('partial', 'Partially Done'),
        ('full', 'Fully Done')
    ], string='Received State', copy=False, default='pending')
    
    @api.depends('vendor_id')
    def _compute_vendor_address(self):
        for rec in self:
            address = rec.vendor_id.name
            if rec.vendor_id.street:
                address += ', ' + rec.vendor_id.name
            if rec.vendor_id.street2:
                address += ', ' + rec.vendor_id.street2
            if rec.vendor_id.city:
                address += ', ' + rec.vendor_id.city
            if rec.vendor_id.country_id:
                address += ', ' + rec.vendor_id.country_id.name
            rec.vendor_address = address

    vendor_address = fields.Char("Address", compute=_compute_vendor_address, store=True)
    
    @api.model
    def default_get(self, fields):
        res = super(PurchaseOrderLC, self).default_get(fields)
        po_id = self.env.context.get('po_id')
        if po_id:
            res['po_id'] = po_id
        return res

    # @api.model
    # def create(self, vals):
    #     polc = super(PurchaseOrderLC, self).create(vals)
    #     if polc.po_id:
    #         polc.po_id.po_lc_id = polc.id
    #         # product name ===========
    #         product_names = ''
    #         for rec in polc.po_id.order_line:
    #             if product_names == '':
    #                 product_names += rec.product_id.name
    #             else:
    #                 product_names += '; ' + rec.product_id.name
    #         polc.item_name = product_names
    #         for rec in polc.po_id.picking_ids:
    #             rec.po_lc_id = polc.id
    #     return polc

    @api.constrains('lc_value','po_value','lc_margin','payable_amount')
    def _check_unique_constraint_product_id(self):
        for rec in self:
            if rec.lc_value < 1 or rec.lc_margin < 1 or rec.amount_total < 1 or rec.payable_amount < 0:
                raise UserError(
                    _("Warning! Amount can't be 0 or less then 0.")
                )

    @api.onchange('po_id')
    def _onchange_po_id(self):
        if self.po_id:
            # product name ===========
            product_names = ''
            for rec in self.po_id.order_line:
                if product_names == '':
                    product_names += rec.product_id.name
                else:
                    product_names += '; ' + rec.product_id.name
            self.item_name = product_names

    def action_state_change(self):
        button_name = self.env.context.get('button_name')
        if button_name == 'confirm':
            if self.po_id:
                self.po_id.po_lc_id = self.id
                for rec in self.po_id.picking_ids:
                    rec.po_lc_id = self.id
            self.state = 'confirm'
        if button_name == 'approve':
            self.state = 'approve'
        if button_name == 'draft':
            self.state = 'draft'
            if self.po_id:
                self.po_id.po_lc_id = None
                for rec in self.po_id.picking_ids:
                    rec.po_lc_id = None
        if button_name == 'done':
            self.state = 'done'
        if button_name == 'cancel':
            self.state = 'cancel'

    def action_purchase_order(self):
        po_obj = self.env['purchase.order'].search([('id', '=', self.po_id.id)], limit=1)
        action_vals = {
            'name': _('Purchase Order'),
            'domain': [('id', '=', po_obj.id)],
            'res_model': 'purchase.order',
            'res_id': po_obj.id,
            'view_mode': 'form',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals
    
    def action_account_move_journal(self):
        account_move_obj = self.env['account.move'].search([('po_lc_id', '=', self.id)])
        if not account_move_obj:
            raise UserError(_('No Journal Entry Found.'))
        action_vals = {
            'name': _('Journal'),
            'domain': [('id', 'in', account_move_obj.ids)],
            'res_model': 'account.move',
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'context': {
                'default_type': 'entry',
                'create' :  False,
                'edit' :  False,
                'delete' :  False,
            },
        }
        return action_vals


class PurchaseOrderLCLine(models.Model):
    _name = "purchase.order.lc.line"
    _description = "purchase.order.lc.line"
    
    head_id = fields.Many2one('purchase.order.lc', ondelete='cascade', required=True)
    shipment_date = fields.Date(string="Shipment Date")
    shipment_amount = fields.Float(string="Shipment Amount")
    shipment_qty = fields.Float(string="Shipment Qty")
    shipment_note = fields.Text(string="Shipment Note")
    shipment_arrival_date = fields.Date(string="Shipment Arrival Date")
    shipment_arrival_amount = fields.Float(string="Shipment Arrival Amount")
    shipment_arrival_qty = fields.Float(string="Shipment Arrival Qty")
    shipment_arrival_note = fields.Text(string="Shipment Arrival Note")
    warehouse_received_date = fields.Date(string="Warehouse Received Date")
    warehouse_received_amount = fields.Float(string="Warehouse Received Amount")
    warehouse_received_qty = fields.Float(string="Warehouse Received Qty")
    warehouse_received_note = fields.Text(string="Warehouse Received Note")
    
class PurchaseOrderLCLineShipment(models.Model):
    _name = "purchase.order.lc.line.shipment"
    _description = 'LC Shipment'    
    _rec_name = 'shipment_no'
    _order = 'shipment_no'
    
    head_id = fields.Many2one('purchase.order.lc', ondelete='cascade', required=True)
    shipment_no = fields.Char(string="Shipment No", required=True)
    shipment_date = fields.Date(string="Date")
    shipment_amount = fields.Float(string="Amount")
    shipment_qty = fields.Float(string="Qty")
    shipment_note = fields.Text(string="Note")
    
class PurchaseOrderLCLineArrival(models.Model):
    _name = "purchase.order.lc.line.arrival"
    _description = 'LC Arrival'    
    _rec_name = 'shipment_id'
    _order = 'shipment_id'
    
    head_id = fields.Many2one('purchase.order.lc', ondelete='cascade', required=True)
    shipment_id = fields.Many2one('purchase.order.lc.line.shipment', string="Shipment No", ondelete='cascade', required=True)
    
    shipment_arrival_date = fields.Date(string="Date")
    shipment_arrival_amount = fields.Float(string="Amount")
    shipment_arrival_qty = fields.Float(string="Qty")
    shipment_arrival_note = fields.Text(string="Note")
    
    @api.constrains('shipment_id')
    def _check_unique_constraint_shipment_id(self):
        for rec in self:
            if rec.shipment_id:
                msg = 'Shipment No "%s"' % rec.shipment_id.shipment_no
                envobj = self.env['purchase.order.lc.line.arrival']
                conditionlist = [('head_id', '=', rec.head_id.id),
                                 ('shipment_id', '=', rec.shipment_id.id)]
                validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    
    
class PurchaseOrderLCLineReceived(models.Model):
    _name = "purchase.order.lc.line.received"
    _description = 'LC Received'    
    _rec_name = 'shipment_id'
    _order = 'shipment_id'
    
    head_id = fields.Many2one('purchase.order.lc', ondelete='cascade', required=True)
    shipment_id = fields.Many2one('purchase.order.lc.line.shipment', string="Shipment No", ondelete='cascade', required=True)
    
    warehouse_received_date = fields.Date(string="Date")
    warehouse_received_amount = fields.Float(string="Amount")
    warehouse_received_qty = fields.Float(string="Qty")
    warehouse_received_note = fields.Text(string="Note")
    
    @api.constrains('shipment_id')
    def _check_unique_constraint_shipment_id(self):
        for rec in self:
            if rec.shipment_id:
                msg = 'Shipment No "%s"' % rec.shipment_id.shipment_no
                envobj = self.env['purchase.order.lc.line.received']
                conditionlist = [('head_id', '=', rec.head_id.id),
                                 ('shipment_id', '=', rec.shipment_id.id)]
                validator.check_duplicate_value(rec, envobj, conditionlist, msg)
    
    