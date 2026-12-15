from odoo import models, exceptions, fields, api, _
from odoo.exceptions import ValidationError
from odoo.addons.helper import validator
from datetime import date
from odoo.exceptions import UserError


class InheritedPurchaseOrderCustomPO(models.Model):
    _inherit = 'purchase.order'
    
    READONLY_STATES = {
        'to approve': [('readonly', True)],
        'to_sec_approve': [('readonly', True)],
        'purchase': [('readonly', True)],
        'done': [('readonly', True)],
        'cancel': [('readonly', True)],
    }

    challan_no = fields.Char(string="Challan No.")
    purchase_referal = fields.Many2one("res.users", string="Purchase Referal", domain=[('is_purchaser', '=', True)], default=lambda self: self.env.user.id if self.env.user.is_purchaser else '')
    po_type = fields.Selection([
        ('local', 'LOCAL'),
        ('foreign', 'FOREIGN')
    ], string='Purchase Type', copy=False, default='local') #readonly=True
    # partner_id = fields.Many2one('res.partner', string="Vendor", domain="[('vendor_type', '=', po_type)]")
    
    partner_id = fields.Many2one('res.partner', string="Vendor")
    
    product_order_lines = fields.One2many('product.order.line', 'order_id', string='Product Lines', states=READONLY_STATES, copy=True)
    is_pre_confirmed = fields.Boolean(default=False, string="PO Confirmed?", copy=False)
    is_rate_confirmed = fields.Boolean(default=False, copy=False)
    
    amount_untaxed_tmp = fields.Monetary(string='Untaxed Amount', compute='_amount_total_tmp', store=True)
    amount_tax_tmp = fields.Monetary(string='Taxes', compute='_amount_total_tmp', store=True)
    amount_total_tmp = fields.Monetary(string='Total', compute='_amount_total_tmp', store=True)
    quantity_total = fields.Integer(string='Total Quantity', compute='_amount_total_quantity', store=True)
    po_comments = fields.Text('Comments')
    is_service_invoice = fields.Boolean(string='Service Invoice', default=False)
    usd_rate = fields.Float(string='Foreign Rate', digits=(16, 3))
    partner_balance_amt = fields.Float(string="Balance", related="partner_id.due_amount")
    currency_id = fields.Many2one("res.currency", string="Currency Type")
    currency_symbol = fields.Char(string="Currency Symbol")
    credit_tenor_date = fields.Date(string='Credit Tenor')
    vehicle_details = fields.Text(string='Vehicle Details', size=100)
    vehicle_no = fields.Char(string='Vehicle No.')
    vehicle_contact_no = fields.Char(string='Vehicle Contact No.')
    global_discount = fields.Float(string="Global Disc.", default=0.000)
    total_discount = fields.Float(string="Total Disc.", default=0.000, compute="_compute_discount_amount")
    total_po_amount = fields.Float(string="Total Amount.", default=0.000, compute="_compute_discount_amount")

    @api.depends("order_line.fixed_discount", "order_line.price_unit")
    def _compute_discount_amount(self):
        for rec in self:
            fixed_discount = sum(self.order_line.mapped('fixed_discount'))
            price_subtotal = sum(self.order_line.mapped('price_subtotal'))
            total_po_amount = fixed_discount + price_subtotal
            rec.total_discount = fixed_discount
            rec.total_po_amount = total_po_amount
            # rec.amount_untaxed = round(rec.amount_untaxed)
            # rec.amount_total = round(rec.amount_total)

    @api.model
    def __def_terms_condition(self):
        terms_cond = self.env['purchase.terms.condition'].search([('id', '!=', False)], order="id asc", limit=1)
        return terms_cond.id

    terms_condition_id = fields.Many2one('purchase.terms.condition', string='Terms & Condition Title',
                                        states=READONLY_STATES, default=lambda self: self.__def_terms_condition())
    terms_condtion_details = fields.Html('Terms Condition Details')
    foreign_currency_type = fields.Many2one('res.currency', 'Foreign Currency',domain="[('name', '!=', 'BDT')]")

    @api.onchange('global_discount')
    def onchange_global_discount(self):
        if self.global_discount:
            count = 0
            for x in self.order_line:
                if x.price_unit:
                    count += 1
            per_product_dis = 0
            if count > 0:
                per_product_dis = self.global_discount / count
            for rec in self.order_line:
                if rec.price_unit:
                    rec.fixed_discount = rec.fixed_discount + per_product_dis
                    rec._onchange_fixed_discount()
                    rec._prepare_compute_all_values()
        else:
            for rec in self.order_line:
                if rec.price_unit:
                    rec.fixed_discount = 0
                    rec.fixed_discount = 0
                    rec.price_unit = rec.price_unit
                    rec._prepare_compute_all_values()

    @api.onchange('terms_condition_id')
    def onchange_terms_condition_id(self):
        if self.terms_condition_id:
            # disc = {
            #     '$total_amount': '<b>' + str(math.floor(self.amount_total_tmp)) + '0</b>',
            #     '$delivery_date': '<b>' + str(self.date_order) + '</b>',
            #     '$supplier_name': '<b>' + str(self.partner_id.name) + '</b>',
            # }
            # final_temrs = re.sub('<[^>]+>', '', self.terms_condition_id.description)
            self.terms_condtion_details = self.terms_condition_id.description
                                          # '\n' +  'Total Amount: ' ' <b>' + str(math.floor(self.amount_total_tmp)) + '0</b>' '\n' + 'Delivery Date: ' ' <b>' + str(self.date_order) + '</b>' + '\n' +  'Supplier Name: ' ' <b>' + str(self.partner_id.name) + '</b>'
        else:
            self.terms_condtion_details = ''

    @api.onchange('usd_rate')
    def onchange_usd_rate(self):
        for rec in self.order_line:
            if rec.usd_price != 0 and self.usd_rate != 0:
                unit_price = rec.usd_price * self.usd_rate
                rec.price_unit = unit_price

    @api.onchange('foreign_currency_type')
    def onchange_currency_id(self):
        for rec in self:
            rec.currency_symbol = self.foreign_currency_type.symbol
        # for rec in self.order_line:
        #     if rec.usd_price != 0 and self.usd_rate != 0:
        #         unit_price = rec.usd_price * self.usd_rate
        #         rec.price_unit = unit_price

    @api.onchange('taxes_id')
    def onchage_taxes_id(self):
        if self.taxes_id:
            taxes = []
            for taxid in self.taxes_id:
                taxes.append(taxid.id)
            for line in self.order_line:
                line.taxes_id = [(6, 0, taxes)]
                #--------------product_order_lines---------
            for a_line in self.product_order_lines:
                a_line.taxes_id = [(6, 0, taxes)]
        else:
            taxes = []
            for line in self.order_line:
                line.taxes_id = [(6, 0, taxes)]
                #--------------product_order_lines---------
            for a_line in self.product_order_lines:
                a_line.taxes_id = [(6, 0, taxes)]


    @api.onchange('purchase_referal')
    def _get_vendor(self):
        for rec in self:
            return {'domain': {'partner_id': [('vendor_type', '=', rec.po_type), ('supplier_rank', '>', '0'), ('id', '=', rec.purchase_referal.vendor_line_ids.vendor_id.ids)]}, 'value': {'partner_id': False}}
            
    @api.depends('product_order_lines.product_total_qty')
    def _amount_total_quantity(self):
        for order in self:
            total_quantity = 0
            for line in order.product_order_lines:
                total_quantity += line.product_total_qty
            order.update({
                'quantity_total': total_quantity
            })
    
    @api.depends('product_order_lines.price_total')
    def _amount_total_tmp(self):
        for order in self:
            amount_untaxed = amount_tax = 0.0
            for line in order.product_order_lines:
                line._compute_amount()
                amount_untaxed += line.price_subtotal
                amount_tax += line.price_tax
            order.update({
                'amount_untaxed_tmp': order.currency_id.round(amount_untaxed),
                'amount_tax_tmp': order.currency_id.round(amount_tax),
                'amount_total_tmp': amount_untaxed + amount_tax,
            })
    
    @api.constrains('po_comments')
    def _check_commets_length(self):
        limit=300
        record = self.po_comments
        field_name = "Comments"    
        validator._check_length(self,record,limit,field_name)

    # def update_discount_amount(self):
    #     if self.global_discount:
    #         count = 0
    #         for x in self.order_line:
    #             if x.price_unit:
    #                 count += 1
    #         per_product_dis = 0
    #         if count > 0:
    #             per_product_dis = self.global_discount / count
    #         for rec in self.order_line:
    #             if rec.price_unit:
    #                 rec.fixed_discount = rec.fixed_discount + per_product_dis
    #                 rec._onchange_fixed_discount()
    #                 rec._prepare_compute_all_values()
    #         self.global_discount = 0

    def clear_discount_amount(self):
        if self.global_discount:
            count = 0
            for x in self.order_line:
                if x.price_unit:
                    count += 1
            per_product_dis = 0
            if count > 0:
                per_product_dis = self.global_discount / count
            for rec in self.order_line:
                if rec.price_unit and rec.fixed_discount:
                    rec.fixed_discount = rec.fixed_discount - per_product_dis
                    rec._onchange_fixed_discount()
                    rec._prepare_compute_all_values()
            self.global_discount = 0


    def button_confirm_pre(self):
        for rec in self:
            rec.is_pre_confirmed = True
            rec.is_rate_confirmed = True

    def button_confirm_rate(self):
        for rec in self:
            rec.is_rate_confirmed = True
            
    def button_confirm(self):
        res = super(InheritedPurchaseOrderCustomPO, self).button_confirm()
        # if backdate po, thn update receipt scheduled date to po date
        key_val = self.env['custom.common.settings'].search([('key', '=', 'po_backdate_allowed')], limit=1)
        if key_val.value:
            if len(self.picking_ids) == 1:
                self.picking_ids.scheduled_date = self.date_order

        if len(self.order_line) < 1:
        # return warning message
            raise ValidationError(_("Warning! You have to add at least one purchase order line."))
        self.write({'state': 'done'})
        for rec in self.picking_ids.move_ids_without_package:
            # rec.quantity_done = rec.purchase_line_id.product_qty
            self.env['stock.move.line'].create({
                'product_id': rec.purchase_line_id.product_id.id,
                'product_uom_id': rec.purchase_line_id.product_uom.id,
                'picking_id': rec.picking_id.id,
                'move_id': rec.id,
                'qty_done': rec.purchase_line_id.product_qty,
                'location_id': self.picking_ids.location_id.id,
                'location_dest_id': self.picking_ids.location_dest_id.id
            })

        # checking product type -- if any type don't match with service type, it will not create auto invoice
        trueChecker = []
        for rec in self.order_line:
            if rec.product_id.type != 'service':
                trueChecker.append(rec.id)

        # creating bill when product type == service
        if len(trueChecker) == 0:
            inv_list = []
            for rec in self.invoice_ids:
                inv_list.append(rec.id)
            invoice_line = []

            for data in self.order_line:
                if data.product_id.type == 'service':
                    if not data.product_id.property_account_income_id:
                        raise UserError(_('You Have To Add Account For This Product \'%s\'.') % (data.product_id.name))
                    moveLineDataService = {
                        'name': data.product_id.name,
                        'parent_state': 'draft',
                        'purchase_line_id': data.id,
                        'partner_id': self.partner_id,
                        'product_id': data.product_id.id,
                        'account_id': data.product_id.property_account_income_id.id,
                        'product_uom_id': data.product_id.uom_id.id,
                        'quantity': data.product_uom_qty,
                        'price_unit': data.price_unit,
                        'is_rounding_line': False,
                        'exclude_from_invoice_tab': False,
                        'is_landed_costs_line': False,
                    }
                    invoice_line.append((0, 0, moveLineDataService))
            if invoice_line != []:
                inv_data = self.env['account.move'].create({
                    'state': 'draft',
                    'po_id': self.id,
                    'lc_no': self.lc_no,
                    'invoice_origin': self.name,
                    'partner_id': self.partner_id,
                    'invoice_date_due': date.today(),
                    'type': 'in_invoice',
                    'name': '/',
                    'invoice_line_ids': invoice_line
                })
                inv_list.append(inv_data['id'])
                self.invoice_ids = [(6, 0, inv_list)]
                self.invoice_count = len(inv_list)
                self.is_service_invoice = True

        return res
    
    @api.onchange('partner_id')
    def onchange_partner_ref(self):
        if self.partner_id:
            if self.partner_id.vendor_code:
                self.partner_ref = self.partner_id.vendor_code
            else:
                self.partner_ref = ""
    
    def button_add_product(self, context=None):
        self.ensure_one()
        #context = self._context.copy()
        view_id = self.env['ir.model.data'].get_object_reference('custom_purchase_order', 'add_purchase_product_wizard_view_form')[1] 
        self.refresh_page()
        return {
                'name': ('Add Product'),
                'view_type': 'form',
                'view_mode': 'form',
                'src_model': 'purchase.order',
                'res_model': 'purchase.product.add.wizard',
                'view_id': view_id,
                'type': 'ir.actions.act_window',
                'tag': 'reload',
                'target':'new',
            }
    def refresh_page(self):
        return { 'type': 'ir.actions.client', 'tag': 'reload'}
    
    def action_check_availability(self):
        for rec in self.order_line:
            rec.check_availability()


class InheritedPOLineCustomPO(models.Model):
    _inherit = 'purchase.order.line'
    _description = 'Purchase Order Line Inherit'
    _rec_name = 'product_id'
    
    is_bonus_product = fields.Boolean(default=False, string="Bonus?")
    sale_price = fields.Float(default=0, compute='_compute_product_price', string='Sale Price',  readonly=True, store=True)
    tax_value = fields.Float(default=0, compute='_compute_tax_value', string='Tax Value',  readonly=True, store=True)
    subtotal_with_tax = fields.Float(default=0, compute='_compute_subtotal_tax_value', string='Subtotal with Tax', readonly=True, store=True)
    usd_price = fields.Float(string='Foreign Unit', digits=(16, 5))
    qty_usd_price = fields.Float(string='Foreign Price', digits=(16, 2),compute='_compute_qty_usd_price',readonly=True, store=True)
    previous_purchase_price = fields.Float(string='Last Purchase Price')

    fixed_discount = fields.Float(string="Fixed Disc.", digits=(16, 4), default=0.0)
    discount = fields.Float(string='% Disc.', digits=(16, 4), default=0.0)

    available_stock = fields.Float(string='On Hand Stock', digits='Product Unit of Measure')

    @api.depends('product_qty', 'price_unit', 'taxes_id', 'discount', 'fixed_discount')
    def _compute_amount(self):
        for line in self:
            vals = line._prepare_compute_all_values()
            taxes = line.taxes_id.compute_all(
                vals['price_unit'],
                vals['currency_id'],
                vals['product_qty'],
                vals['product'],
                vals['partner'])
            line.update({
                'price_tax': sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),
                'price_total': taxes['total_included'],
                'price_subtotal': taxes['total_excluded'],
            })

    @api.onchange("discount")
    def _onchange_discount(self):
        for line in self:
            if line.discount != 0:
                self.fixed_discount = 0.0
                fixed_discount = 0.0
                if self.price_unit:
                    fixed_discount = (line.price_unit * line.product_qty) * (line.discount / 100.0)
                line.update({"fixed_discount": fixed_discount})
            if line.discount == 0:
                fixed_discount = 0.000
                line.update({"fixed_discount": fixed_discount})

    @api.onchange("fixed_discount")
    def _onchange_fixed_discount(self):
        for line in self:
            if line.fixed_discount != 0:
                self.discount = 0.0
                discount = 0.0
                if self.price_unit:
                    discount = ((self.product_qty * self.price_unit) - ((self.product_qty * self.price_unit) - self.fixed_discount)) / (self.product_qty * self.price_unit) * 100 or 0.0
                line.update({"discount": discount})
            if line.fixed_discount == 0:
                discount = 0.0
                line.update({"discount": discount})

    def _prepare_compute_all_values(self):
        self.ensure_one()
        price_unit_w_discount = self.price_unit
        if self.discount != 0:
            if self.price_unit:
                price_unit_w_discount = self.price_unit * (1 - (self.discount / 100.0))

        return {
            'price_unit': price_unit_w_discount,
            'currency_id': self.order_id.currency_id,
            'product_qty': self.product_qty,
            'product': self.product_id,
            'partner': self.order_id.partner_id,
        }

    def _get_products(self):
        if self.env.context.get('is_saleable'):
            return ['&', ('sale_ok', '=', True), ('purchase_ok', '=', True), ('state', '=', 'approve'), '|', ('company_id', '=', False), ('company_id', '=', self.env.company.id)]
        else:
            return ['&', ('sale_ok', '=', False), ('purchase_ok', '=', True), ('state', '=', 'approve'), '|', ('company_id', '=', False), ('company_id', '=', self.env.company.id)]

    product_id = fields.Many2one('product.product', string='Product', domain=_get_products, change_default=True)

    # @api.constrains('price_unit')
    # def _check_price_unit(self):
    #     if not self.is_bonus_product:
    #         if self.price_unit < 1:
    #             raise exceptions.ValidationError(_('Unit Price should be Greater than zero!'))

    @api.onchange('usd_price','product_qty')
    def onchange_usd_price(self):
        if self.usd_price != 0 and self.order_id.usd_rate != 0:
            unit_price = self.usd_price * self.order_id.usd_rate
            self.price_unit = unit_price

    @api.depends('product_id')
    def _compute_product_price(self):
        for rec in self:
            rec.sale_price = rec.product_id.list_price

    @api.onchange('po_id.partner_id', 'product_id')
    def _onchange_previous_purchase_price(self):
        for rec in self:
            purchase_order_line_obj = self.env['purchase.order.line'].search(
                [('order_id.state', '=', 'done'), ('product_id', '=', rec.product_id.id)], order='id desc', limit=1)
            if purchase_order_line_obj:
                rec.previous_purchase_price = purchase_order_line_obj['price_unit']
            else:
                rec.previous_purchase_price = 0.00

    @api.depends('price_unit', 'taxes_id', 'product_qty')
    def _compute_tax_value(self):
        for rec in self:
            if len(rec.taxes_id) < 1:
                rec.tax_value = 0
            
            tax_amount = 0            
            for taxrow in rec.taxes_id:
                tax_amount += taxrow.amount
                
            calculate_tax_sum = rec.price_subtotal * tax_amount
            calculate_tax_total = calculate_tax_sum / 100                
            rec.tax_value = calculate_tax_total

    @api.depends('tax_value',  'price_subtotal')
    def _compute_subtotal_tax_value(self):
        for rec in self:
            tax_subtotal_sum = rec.price_subtotal + rec.tax_value
            rec.subtotal_with_tax = tax_subtotal_sum

    @api.depends('usd_price',  'product_qty')
    def _compute_qty_usd_price(self):
        for rec in self:
            sum_usd = rec.usd_price * rec.product_qty
            rec.qty_usd_price = sum_usd

    @api.depends('product_uom', 'product_qty', 'product_id.uom_id')
    def _get_product_purchase_description(self, product_lang):
        self.ensure_one()
        name = ''
        if self.product_id.description_purchase:
            name = self.product_id.description_purchase
        self.display_name = self.product_id.name
        return name

    def check_availability(self):
        for rec in self:
            if rec.product_id:
                rec.available_stock = rec.product_id.qty_available
            else:
                rec.available_stock = 0

