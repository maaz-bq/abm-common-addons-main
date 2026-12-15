from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.helper import validator
from datetime import datetime, timedelta


class PurchaseRequest(models.Model):
    _name = "purchase.request"
    _description = "Purchase Request Information"
    _order = "id desc"

    name = fields.Char(string='Purchase Request Name', required=True, copy=False, readonly=True,
                       states={'draft': [('readonly', False)]}, index=True, default=lambda self: _('New'))
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        ('cancel', 'Cancelled'),
    ], string='Purchase Request Status', readonly=True, copy=False, index=True, tracking=3, default='draft')
    request_line_ids = fields.One2many('purchase.request.line', 'po_request_id', string='Purchase Request Line',
                                           copy=True,
                                           states={'cancel': [('readonly', True)], 'confirm': [('readonly', True)]},
                                           tracking=3)
    is_done = fields.Boolean(default=False, copy=False, tracking=True)
    requisition_id = fields.Many2one('requisition.requisition', copy=False)

    # state changing actions
    def action_approve(self):
        for rec in self:
            rec.state = 'approve'

    def action_cancel(self):
        self.state = 'cancel'

    def action_draft(self):
        orders = self.filtered(lambda s: s.state in ['cancel', 'confirm', 'approve', 'merge', 'issued', 'cancel'])
        return orders.write({
            'state': 'draft',
        })

    def action_show_po(self):
        po_obj = self.env['purchase.order'].search([('po_request_id', '=', self.id)])
        if not po_obj:
            raise UserError(_('No PO Found.'))
        action_vals = {
            'name': _('Purchase Order'),
            'domain': [('id', 'in', po_obj.ids)],
            'res_model': 'purchase.order',
            'res_id': False,
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window'
        }
        return action_vals

    def action_reset_pending_qty(self):
        po_type = self.env.context.get('po_type')
        if po_type == '0':
            for rec in self.request_line_ids:
                rec.po_qty = 0
        else:
            for rec in self.request_line_ids:
                rec.po_qty = rec.demand_qty - rec.done_qty
        
    def action_open_po_wizard(self):
        for rec in self.request_line_ids:
            if rec.demand_qty - rec.done_qty < rec.po_qty:
                raise UserError(_("Warning! PO Qty can't be greater than Demand Qty."))
            if rec.po_qty < 0:
                raise UserError(_("Warning! Qty must be positive."))
        # if self.production_done_qty < 1:
        #     production_done_qty = self.qty_produced
        # else:
        #     production_done_qty = self.qty_produced - self.production_done_qty
        # if production_done_qty < 1:
        #     raise UserError(_("Warning! Nothing to Produce."))
        action_ctx = dict(self.env.context)
        return {
            'name': _('Create Purchase Order'),
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'purchase.creation.wizard',
            'view_id': False,
            'target': 'new',
            'context': {
                'context': action_ctx,
                'pr_id': self.id,
            }
        }


class PurchaseRequestLine(models.Model):
    _name = "purchase.request.line"
    _description = "Purchase Request Line Information"

    po_request_id = fields.Many2one('purchase.request', ondelete='cascade', required=True)
    sequence = fields.Integer(index=True, help="Gives the sequence no.", default=1)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        ('cancel', 'Cancelled'),
    ], related='po_request_id.state', string='Purchase Request Status', readonly=True, copy=False, store=True,
        default='draft')
    demand_qty = fields.Float(string='Demand Qty.', default=0.0, help='Product Demand Quantity', required=True,
                              tracking=True)
    po_qty = fields.Float(string='Pending PO Qty', copy=True)
    done_qty = fields.Float(string='Done Qty', copy=True)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    product_uom = fields.Many2one('uom.uom', string='UoM', related='product_id.uom_id', readonly=True,
                                  domain="[('category_id', '=', product_uom_category_id)]", store=True)
    product_available_qty = fields.Float(string='Available Qty', readonly=True, store=True)
    minimum_stock_qty = fields.Float(string='Minimum stock Qty', readonly=True, store=True)
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id', readonly=True, store=True)
    po = fields.Boolean(default=False, string="PO", copy=False)
    po_ref_ids = fields.Many2many('purchase.order', string="Purchase Order", copy=False)
    is_done = fields.Boolean(default=False, copy=False, tracking=True)


    @api.onchange('po_qty')
    def _onchange_po_qty(self):
        if self.po_qty:
            if self.demand_qty - self.done_qty < self.po_qty:
                raise UserError(_("Warning! PO Qty can't be greater than Demand and Done Qty."))
            if self.po_qty < 0:
                raise UserError(_("Warning! Qty must be positive."))

    #     # product = self.env['product.product'].browse(self.product_id.id)
    #     available_qty = self.product_id.with_context({'location': self.po_request_id.source_location.id}).qty_available
    #     self.product_available_qty = available_qty
    #     self.minimum_stock_qty = self.product_id.product_tmpl_id.minimum_stock_qty
    #
    #     # available_qty = self.product_available_qty
    #     demand_qty = self.demand_qty
    #     gap_qty = available_qty - demand_qty
    #     actual_gap_qty = gap_qty - self.minimum_stock_qty
    #     # if gap_qty < 0:
    #     #     gap_qty = 0
    #     self.gap_qty = actual_gap_qty

    @api.constrains('po_qty')
    def _constrains_date_check(self):
        for rec in self:
            if rec.demand_qty - rec.done_qty < rec.po_qty:
                raise UserError(_("Warning! PO Qty can't be greater than Demand Qty."))
            if rec.po_qty < 0:
                raise ValidationError(_('Qty can not be negative.'))
