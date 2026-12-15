from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import date, datetime
from num2words import num2words
from odoo.addons.helper import validator


class InheritedSaleOrderInheritCustomSale(models.Model):
    _inherit = 'sale.order'

    partner_id = fields.Many2one(
        'res.partner', string='Customer', readonly=True,
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
        required=True, change_default=True, index=True, tracking=1, ondelete="restrict",
        domain="[('customer_rank', '>', 0), '|', ('company_id', '=', False), ('company_id', '=', company_id)]")
    ref_no = fields.Char(string="Reference No.")
    is_service_invoice = fields.Boolean(string='Service Invoice', default=False)
    is_reserved_stock = fields.Boolean(string='Reserve Stock', default=False)
    partner_balance_amt = fields.Float(string="Balance", related="partner_id.due_amount")
    credit_diff = fields.Float(string="Credit Difference")
    delivery_address = fields.Text(string='Delivery Address', size=100)
    courier_id = fields.Many2one('res.partner', string='Courier', domain=[('is_courier', '=', True)])
    reserve_stock_user_id = fields.Many2one('res.users', string='Reserve Stock User')
    unreserve_stock_user_id = fields.Many2one('res.users', string='Unreserve Stock User')
    reserve_stock_date = fields.Datetime(string='Reserve Stock Datetime')
    unreserve_stock_date = fields.Datetime(string='Unreserve Stock Datetime')

    courier_payment_type = fields.Selection([
        ('bank', 'Bank'),
        ('cash', 'Cash'),
        ('bkash', 'bKash'),
        ('nagad', 'Nagad'),
        ('posm', 'POS Machine'),
        ('due', 'Due'),
        ('condition', 'Condition')
    ], string='Courier Payment Type', copy=False, index=True)
    partner_code = fields.Char(related='partner_id.partner_code')
    work_order_ref = fields.Char(string="Work Order Reference")
    # payment_method = fields.Selection(string="Payment Method", related='partner_id.payment_method')
    # not used field =====
    payment_method = fields.Selection([
        ('cash', 'No'),
        ('credit', 'Yes')], string='Is Credit Check?')
    # used field =====
    sale_payment_method = fields.Selection([
        ('cash', 'No'),
        ('credit', 'Yes')], string='Is Credit Check?')
    credit_amount = fields.Integer(string='Credit Limit')
    customer_reference_id = fields.Many2one('res.users', string='Customer Reference')
    limit_approver_id = fields.Many2one('res.users', string='Credit Limit Approver')
    limit_approver_date = fields.Date(string='Credit Limit Approved Time')
    credit_tenor_date = fields.Date(string='Credit Tenor')
    base_id = fields.Many2one('region.list', string='Region (Base)', domain="[('type', '=', 'base')]")
    vehicle_details = fields.Text(string='Vehicle Details', size=100)
    vehicle_no = fields.Char(string='Vehicle No.')
    vehicle_contact_no = fields.Char(string='Vehicle Contact No.')
    credit_days = fields.Integer(string='Credit Days')

    @api.onchange('partner_id')
    def _onchange_partner_id_base_id(self):
        if self.partner_id:
            return {'domain': {'base_id': [('id', '=', self.partner_id.base_id.id)]},
                    'value': {'base_id': self.partner_id.base_id.id}}

    @api.onchange('base_id')
    def _onchange_base_id(self):
        # base
        if self.base_id:
            id = self.base_id.id
            region_ids = self.env['region.list.employee'].search([('region_list_id', '=', id)])
            if region_ids:
                return {'domain': {'user_id': [('id', 'in', region_ids.employee_user_id.ids)]},
                        'value': {'user_id': None}
                        }
            else:
                # territory
                parent_id1 = self.base_id.parent_id
                if parent_id1:
                    id = parent_id1.id
                    region_ids = self.env['region.list.employee'].search([('region_list_id', '=', id)])
                    if region_ids:
                        return {'domain': {'user_id': [('id', 'in', region_ids.employee_user_id.ids)]},
                                'value': {'user_id': None}
                                }
                    else:
                        # region
                        parent_id2 = parent_id1.parent_id
                        if parent_id2:
                            id = parent_id2.id
                            region_ids = self.env['region.list.employee'].search([('region_list_id', '=', id)])
                            if region_ids:
                                return {'domain': {'user_id': [('id', 'in', region_ids.employee_user_id.ids)]},
                                        'value': {'user_id': None}
                                        }
                            else:
                                # division
                                parent_id3 = parent_id2.parent_id
                                if parent_id3:
                                    id = parent_id3.id
                                    region_ids = self.env['region.list.employee'].search([('region_list_id', '=', id)])
                                    if region_ids:
                                        return {'domain': {'user_id': [('id', 'in', region_ids.employee_user_id.ids)]},
                                                'value': {'user_id': None}
                                                }
                                    else:
                                        # wings
                                        parent_id4 = parent_id3.parent_id
                                        if parent_id4:
                                            id = parent_id4.id
                                            region_ids = self.env['region.list.employee'].search(
                                                [('region_list_id', '=', id)])
                                            if region_ids:
                                                return {'domain': {
                                                    'user_id': [('id', 'in', region_ids.employee_user_id.ids)]},
                                                    'value': {'user_id': None}
                                                }
                                            else:
                                                # national
                                                parent_id5 = parent_id4.parent_id
                                                if parent_id5:
                                                    id = parent_id5.id
                                                    region_ids = self.env['region.list.employee'].search(
                                                        [('region_list_id', '=', id)])
                                                    if region_ids:
                                                        return {'domain': {
                                                            'user_id': [('id', 'in', region_ids.employee_user_id.ids)]},
                                                            'value': {'user_id': None}
                                                        }

        else:
            return {'domain': {'user_id': []}, 'value': {'user_id': None}}

    @api.onchange('customer_reference_id')
    def _onchange_customer_reference_id(self):
        if self.customer_reference_id:
            partner_ids = self.env['res.partner'].search([('reference_id', '=', self.customer_reference_id.id)]).ids
            if partner_ids:
                return {'domain': {'partner_id': [('id', 'in', partner_ids)]}}
            else:
                return {'domain': {'partner_id': []}}
        else:
            return {'domain': {'partner_id': []}}

    @api.onchange('partner_id')
    def _onchange_partner_id_on_customer_reference_id(self):
        for rec in self:
            rec.sale_payment_method = rec.partner_id.payment_method
            rec.credit_amount = rec.partner_id.credit_amount
            rec.credit_days = rec.partner_id.credit_days
            rec.credit_diff = rec.partner_id.credit_amount - rec.partner_balance_amt
            if rec.partner_id.reference_id:
                rec.customer_reference_id = rec.partner_id.reference_id.id
            else:
                rec.customer_reference_id = None

    # @api.onchange('partner_id')
    # def _onchange_partner_id(self):
    #     if self.partner_id:
    #         for rec in self:
    #             rec.payment_method = rec.partner_id.payment_method
    #             rec.credit_amount = rec.partner_id.credit_amount
    #             rec.credit_diff = rec.partner_id.credit_amount - rec.partner_balance_amt

    @api.onchange('user_id')
    def _onchange_shop_location_domain(self):
        for rec in self:
            if rec.user_id.work_location_id:
                return {'domain': {'shop_id': [('id', '=', rec.user_id.work_location_id.id)]},
                        'value': {'shop_id': rec.user_id.work_location_id}}
            else:
                return {'domain': {'shop_id': [('usage', '=', 'internal'), ('state', '=', 'done')]},
                        'value': {'shop_id': False}}

    shop_id = fields.Many2one("stock.location", string='Branch Location',
                              default=lambda self: self.env.user.work_location_id)

    def skip_credit_limit(self):
        self.sale_payment_method = 'cash'
        self.action_confirm()
        self.limit_approver_id = self.env.user.id
        self.limit_approver_date = datetime.today().date()

    def _get_credit_standing_errors(self):
        """Credit limit + credit days violations (no raise, payment-method agnostic)."""
        self.ensure_one()
        errors = []
        if self.amount_total > self.credit_diff:
            errors.append(_(
                'Total amount is more than credit limit amount.'
            ))
        if self.partner_balance_amt and self.partner_balance_amt > 0:
            unpaid_invoices = self.env['account.move'].search([
                ('partner_id', '=', self.partner_id.id),
                ('state', '=', 'posted'),
                ('amount_residual', '>', 0),
                ('type', '=', 'out_invoice'),
            ], order='invoice_date_due ASC', limit=1)
            if unpaid_invoices:
                earliest_invoice = unpaid_invoices[0]
                if earliest_invoice.invoice_date_due:
                    days_overdue = (
                        date.today() - earliest_invoice.invoice_date_due
                    ).days
                    if self.credit_days and days_overdue > self.credit_days:
                        errors.append(_(
                            'Customer has overdue invoices. The unpaid invoice '
                            '(Invoice: %s, Due Date: %s) is %d days overdue, which '
                            'exceeds the allowed credit days (%d days). Please clear '
                            'outstanding invoices before creating new credit sales.'
                        ) % (
                            earliest_invoice.name or 'N/A',
                            earliest_invoice.invoice_date_due.strftime(
                                '%Y-%m-%d'
                            ),
                            days_overdue,
                            self.credit_days,
                        ))
        return errors

    def _check_credit_sale_constraints(self):
        """Raise ValidationError if credit limit or credit days rules fail."""
        for rec in self:
            if rec.sale_payment_method != 'credit':
                continue
            errors = rec._get_credit_standing_errors()
            if errors:
                raise ValidationError(errors[0])

        # --- OLD LOGIC (kept for fallback; superseded by _get_credit_standing_errors) ---
        # for rec in self:
        #     if rec.sale_payment_method != 'credit':
        #         continue
        #     if rec.amount_total > rec.credit_diff:
        #         raise ValidationError(_(
        #             'Total amount is more than credit limit amount.'
        #         ))
        #     if not rec.partner_balance_amt or rec.partner_balance_amt <= 0:
        #         continue
        #     unpaid_invoices = self.env['account.move'].search([
        #         ('partner_id', '=', rec.partner_id.id),
        #         ('state', '=', 'posted'),
        #         ('amount_residual', '>', 0),
        #         ('type', '=', 'out_invoice'),
        #     ], order='invoice_date_due ASC', limit=1)
        #     if not unpaid_invoices:
        #         continue
        #     earliest_invoice = unpaid_invoices[0]
        #     if not earliest_invoice.invoice_date_due:
        #         continue
        #     days_overdue = (date.today() - earliest_invoice.invoice_date_due).days
        #     if rec.credit_days and days_overdue > rec.credit_days:
        #         raise ValidationError(_(
        #             'Customer has overdue invoices. The unpaid invoice '
        #             '(Invoice: %s, Due Date: %s) is %d days overdue, which '
        #             'exceeds the allowed credit days (%d days). Please clear '
        #             'outstanding invoices before creating new credit sales.'
        #         ) % (
        #             earliest_invoice.name or 'N/A',
        #             earliest_invoice.invoice_date_due.strftime('%Y-%m-%d'),
        #             days_overdue,
        #             rec.credit_days,
        #         ))

    def action_confirm(self):
        if len(self.order_line) < 1:
            raise ValidationError(_('Product Mandatory.'))
        date_order = self.date_order

        # save qty_available_frozen and virtual_available_frozen
        for rec in self.order_line:
            rec.write({
                'qty_available_frozen': rec.product_id.qty_available,
                'virtual_available_frozen': rec.product_id.virtual_available
            })
        res = super(InheritedSaleOrderInheritCustomSale, self).action_confirm()
        # if backdate sale, thn update delivery scheduled date to po date
        self.date_order = date_order
        key_val = self.env['custom.common.settings'].search([('key', '=', 'sale_backdate_allowed')], limit=1)
        if key_val.value:
            if len(self.picking_ids) == 1:
                self.picking_ids.scheduled_date = date_order

        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company_id.id)], limit=1)
        stock_location = warehouse.lot_stock_id.id
        if self.shop_id:
            self.picking_ids.location_id = self.shop_id
            for rec in self.picking_ids.move_line_ids_without_package:
                rec.location_id = self.shop_id
        else:
            self.picking_ids.location_id = stock_location
        # sending sms to customer
        self.send_sms_notification()

        # for rec in self:
        #     if rec.sale_payment_method == 'credit':
        #         if rec.amount_total > rec.credit_diff:
        #             raise ValidationError(_('Total amount is more than credit limit amount.'))
                
        #         # Check if partner has outstanding credit and if oldest unpaid invoice exceeds credit days
        #         if rec.partner_balance_amt and rec.partner_balance_amt > 0:
        #             # Find the earliest unpaid invoice for this partner
        #             unpaid_invoices = self.env['account.move'].search([
        #                 ('partner_id', '=', rec.partner_id.id),
        #                 ('state', '=', 'posted'),
        #                 ('amount_residual', '>', 0),
        #                 ('type', '=', 'out_invoice')  # Customer invoices
        #             ], order='invoice_date_due ASC', limit=1)
                    
        #             if unpaid_invoices:
        #                 earliest_invoice = unpaid_invoices[0]
        #                 if earliest_invoice.invoice_date_due:
        #                     today = date.today()
        #                     days_overdue = (today - earliest_invoice.invoice_date_due).days
                            
        #                     if rec.credit_days and days_overdue > rec.credit_days:
        #                         raise ValidationError(
        #                             _('Customer has overdue invoices. The unpaid invoice (Invoice: %s, Due Date: %s) is %d days overdue, which exceeds the allowed credit days (%d days). Please clear outstanding invoices before creating new credit sales.')
        #                             % (earliest_invoice.name or 'N/A', 
        #                                earliest_invoice.invoice_date_due.strftime('%Y-%m-%d'),
        #                                days_overdue,
        #                                rec.credit_days)
        #                         )
        self._check_credit_sale_constraints()

        check_availability_warning = self.env['custom.common.settings'].search([('key', '=', 'hide_check_availability_warning'), ('value', '=', True)])

        for rec in self.order_line:
            if rec.product_id.type != 'service':
                if rec.product_uom_qty < 0:
                    raise ValidationError(_("'%s' quantity must be greater than 0.") % rec.product_id.name)
                if rec.product_uom_qty > rec.available_stock and not check_availability_warning:
                    route_actions = set(rec.product_id.route_ids.rule_ids.mapped('action'))
                    if 'manufacture' not in route_actions:
                        raise ValidationError(_('Given quantity is more than available quantity.'))

                rec.order_reserve_stock = rec.product_uom_qty

        # for rec in self.picking_ids.move_ids_without_package:
        #     # rec.quantity_done = rec.purchase_line_id.product_qty
        #     self.env['stock.move.line'].create({
        #         'product_id': rec.sale_line_id.product_id.id,
        #         'product_uom_id': rec.sale_line_id.product_uom.id,
        #         'picking_id': self.picking_ids.id,
        #         'move_id': rec.id,
        #         'qty_done': rec.sale_line_id.product_uom_qty,
        #         'location_id': self.picking_ids.location_id.id,
        #         'location_dest_id': self.picking_ids.location_dest_id.id
        #     })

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
                        'account_id': data.product_id.property_account_income_id.id,
                        'name': data.product_id.name,
                        'parent_state': 'draft',
                        'sale_line_ids': [(6, 0, [data.id])],
                        'partner_id': self.partner_id,
                        'product_id': data.product_id.id,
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
                    'order_id': self.id,
                    'invoice_origin': self.name,
                    'partner_id': self.partner_id,
                    'invoice_date_due': date.today(),
                    'type': 'out_invoice',
                    'name': '/',
                    'invoice_line_ids': invoice_line
                })
                inv_list.append(inv_data['id'])
                self.invoice_ids = [(6, 0, inv_list)]
                self.invoice_count = len(inv_list)
                self.is_service_invoice = True
        self.write({'state': 'done', 'is_reserved_stock': True, 'reserve_stock_user_id': self.env.user,
                    'reserve_stock_date': datetime.now()})

        return res

    def action_cancel(self):
        res = super(InheritedSaleOrderInheritCustomSale, self).action_cancel()
        if self.is_reserved_stock == True:
            for rec in self.order_line:
                if rec.product_id.type != 'service':
                    rec.order_reserve_stock = 0
            self.is_reserved_stock = False
            self.unreserve_stock_user_id = self.env.user
            self.unreserve_stock_date = datetime.now()
        return res

    def action_reserve_stock(self):
        if self.is_reserved_stock == False:
            for rec in self.order_line:
                if rec.product_id.type != 'service':
                    if rec.product_uom_qty > rec.act_available_stock:
                        raise ValidationError(_('Product not available for reserve.'))
                    rec.order_reserve_stock = rec.product_uom_qty
            self.is_reserved_stock = True
            self.reserve_stock_user_id = self.env.user
            self.reserve_stock_date = datetime.now()

    def action_unreserve_stock(self):
        if self.is_reserved_stock == True:
            for rec in self.order_line:
                if rec.product_id.type != 'service':
                    rec.order_reserve_stock = 0
            self.is_reserved_stock = False
            self.unreserve_stock_user_id = self.env.user
            self.unreserve_stock_date = datetime.now()

    def action_check_availability(self):
        for rec in self.order_line:
            rec.check_availability()

    def send_sms_notification(self):
        template_obj = self.env['sms.template.custom'].search([('type', '=', 'sale'), ('is_active', '=', True)],
                                                              limit=1)
        if template_obj:
            sms_obj = self.env['sms.outbox.details']

            sms_text = template_obj.sms_format
            cus_name = self.partner_id.name
            final_sms = sms_text.replace('$customer_name', cus_name).replace('$sale_amount',
                                                                             str(self.amount_total)).replace(
                '$order_no', str(self.name))
            # sms_obj = self.env['sms.api'].sudo()
            # sms_obj.custom_send_sms_api(self.partner_id.mobile, final_sms)
            mobile = ''
            if self.partner_id.mobile:
                mobile = self.partner_id.mobile
            else:
                raise UserError(_('Required Customer Mobile No.'))

            sms_data = {'module_name': '4',
                        'source_ref': 'Order:' + self.name,
                        'mobile_no': self.partner_id.mobile,
                        'msg_body': final_sms,
                        'is_header_sent': template_obj.is_header_sent,
                        'is_footer_sent': template_obj.is_footer_sent,
                        'header_text': template_obj.header_text,
                        'footer_text': template_obj.footer_text
                        }
            sms_obj.sudo().create(sms_data)

        return True

    @api.model
    def create(self, vals):
        res = super(InheritedSaleOrderInheritCustomSale, self).create(vals)
        for rec in res.order_line:
            rec.cost_price = rec.product_id.standard_price
            rec.other_cost_price = rec.product_id.other_cost
            rec.cost_rate = rec.product_id.standard_price + rec.product_id.other_cost
        return res

    def amount_in_words(self, amount):
        amount_in_words = "".join(num2words(amount, lang='en_IN').title().replace("-", " ")).replace(",",
                                                                                                     "") + " Taka Only"

        return amount_in_words


class InheritedSaleOrderLineInheritCustomSale(models.Model):
    _inherit = 'sale.order.line'
    _description = 'Inherited Sales Order Line Inherit Custom Sale'

    cost_price = fields.Monetary(string='Cost Price', store=True)
    other_cost_price = fields.Monetary(string='Other Cost Price', store=True)
    cost_rate = fields.Monetary(string='Cost Rate', store=True)
    available_stock = fields.Float(string='On Hand Stock', digits='Product Unit of Measure')
    act_available_stock = fields.Float(string='Available Stock', compute='_compute_act_available_stock', store=True,
                                       digits='Product Unit of Measure')
    order_reserve_stock = fields.Float(string='Order Reserve Stock', digits='Product Unit of Measure')
    previous_sales_price = fields.Float(string='Last Sales Price')
    minimum_stock_qty = fields.Float(string='Minimum Stock', digits='Product Unit of Measure')
    product_type = fields.Selection(related='product_id.type', string='Product Type')
    qty_available_frozen = fields.Float(string='Frozen On Hand')
    virtual_available_frozen = fields.Float(string='Frozen Forecasted')
    fg_line_ids = fields.One2many(
        'single.line.mo.fg.line',
        'sale_order_line_id',
        string='FG Lines',
        required=False
    )
    pricelist_discount = fields.Float(
        string='Pricelist Discount (%)',
        digits='Discount',
        compute='_compute_pricelist_discount',
        store=True,  # optional - if you need it stored for reports; else store=False
        readonly=True,
        help='Percentage discount applied by the selected pricelist on this line.'
    )

    def check_availability(self):
        for rec in self:
            reserve_stock = self.env['sale.order.line'].search(
                [('product_id', '=', rec.product_id.id), ('order_id.is_reserved_stock', '=', True),
                 ('order_id.shop_id', '=', rec.order_id.shop_id.id)])
            if rec.product_id:
                available_qty = rec.product_id.with_context({'location': rec.order_id.shop_id.id}).qty_available
                rec.available_stock = available_qty
                rec.act_available_stock = rec.available_stock - sum(reserve_stock.mapped('order_reserve_stock'))
            else:
                rec.available_stock = 0
                rec.act_available_stock = 0

    @api.onchange('product_id')
    def _onchange_available_stock(self):
        for rec in self:
            if rec.product_id:
                available_qty = rec.product_id.with_context({'location': rec.order_id.shop_id.id}).qty_available
                rec.available_stock = available_qty
                rec.minimum_stock_qty = rec.product_id.minimum_stock_qty
            else:
                rec.available_stock = 0
                rec.minimum_stock_qty = 0

    @api.depends('available_stock')
    def _compute_act_available_stock(self):
        for rec in self:
            reserve_stock = self.env['sale.order.line'].search(
                [('product_id', '=', rec.product_id.id), ('order_id.is_reserved_stock', '=', True),
                 ('order_id.shop_id', '=', rec.order_id.shop_id.id)])
            rec.act_available_stock = rec.available_stock - sum(reserve_stock.mapped('order_reserve_stock'))

    @api.onchange('order_id.partner_id', 'product_id')
    def _onchange_previous_sales_price(self):
        for rec in self:
            sale_order_line_obj = self.env['sale.order.line'].search(
                [('order_id.state', '=', 'done'), ('order_id.partner_id', '=', rec.order_id.partner_id.id),
                 ('product_id', '=', rec.product_id.id)], order='order_id ASC', limit=1)
            if sale_order_line_obj:
                rec.previous_sales_price = sale_order_line_obj['price_unit']
            else:
                rec.previous_sales_price = 0.00

    @api.constrains('product_id')
    def _check_unique_constraint(self):
        """ Check unique name """
        for rec in self:
            msg = "%s" % rec.product_id.display_name
            envobj = self.env['sale.order.line']
            conditionlist = [('order_id', '=', rec.order_id.id), ('product_id', '=', rec.product_id.id)]

            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
    
    # pricelist discount calculation
    @api.depends(
        'product_id', 'product_uom', 'product_uom_qty',
        'order_id.pricelist_id', 'order_id.partner_id', 'order_id.date_order'
    )
    def _compute_pricelist_discount(self):
        for line in self:
            if not (line.product_id and line.product_uom and line.order_id.pricelist_id and line.order_id.partner_id):
                line.pricelist_discount = 0.0
                continue

            product_context = dict(
                self.env.context,
                partner_id=line.order_id.partner_id.id,
                date=line.order_id.date_order,
                uom=line.product_uom.id
            )

            price, rule_id = line.order_id.pricelist_id.with_context(product_context).get_product_price_rule(
                line.product_id, line.product_uom_qty or 1.0, line.order_id.partner_id
            )
            list_price, currency = line.with_context(product_context)._get_real_price_currency(
                line.product_id, rule_id, line.product_uom_qty, line.product_uom, line.order_id.pricelist_id.id
            )

            if list_price != 0:
                if line.order_id.pricelist_id.currency_id != currency:
                    list_price = currency._convert(
                        list_price,
                        line.order_id.pricelist_id.currency_id,
                        line.order_id.company_id or self.env.company,
                        line.order_id.date_order or fields.Date.today()
                    )
                discount = (list_price - price) / list_price * 100
                if (discount > 0 and list_price > 0) or (discount < 0 and list_price < 0):
                    line.pricelist_discount = discount
                else:
                    line.pricelist_discount = 0.0
            else:
                line.pricelist_discount = 0.0

    # shop_id = fields.Many2one("stock.location", string='Shop Location', compute='_compute_qty_at_date')
    #
    # @api.depends('product_id', 'customer_lead', 'product_uom_qty', 'product_uom', 'order_id.shop_id','order_id.commitment_date')
    # def _compute_qty_at_date(self):
    #     """ Compute the quantity forecasted of product at delivery date. There are
    #     two cases:
    #      1. The quotation has a commitment_date, we take it as delivery date
    #      2. The quotation hasn't commitment_date, we compute the estimated delivery
    #         date based on lead time"""
    #     qty_processed_per_product = defaultdict(lambda: 0)
    #     grouped_lines = defaultdict(lambda: self.env['sale.order.line'])
    #     # We first loop over the SO lines to group them by warehouse and schedule
    #     # date in order to batch the read of the quantities computed field.
    #     for line in self:
    #         if not (line.product_id and line.display_qty_widget):
    #             continue
    #         line.warehouse_id = line.order_id.warehouse_id
    #         line.shop_id = line.order_id.shop_id
    #         if line.order_id.commitment_date:
    #             date = line.order_id.commitment_date
    #         else:
    #             date = line._expected_date()
    #         grouped_lines[(line.shop_id.id, date)] |= line
    #
    #     treated = self.browse()
    #     for (shop, scheduled_date), lines in grouped_lines.items():
    #         product_qties = lines.mapped('product_id').with_context(to_date=scheduled_date, location=shop).read([
    #             'qty_available',
    #             'free_qty',
    #             'virtual_available',
    #         ])
    #         qties_per_product = {
    #             product['id']: (product['qty_available'], product['free_qty'], product['virtual_available'])
    #             for product in product_qties
    #         }
    #         # print(qties_per_product)
    #         for line in lines:
    #             line.scheduled_date = scheduled_date
    #             qty_available_today, free_qty_today, virtual_available_at_date = qties_per_product[line.product_id.id]
    #             # print(qty_available_today)
    #             # print(free_qty_today)
    #             # print(virtual_available_at_date)
    #             line.qty_available_today = qty_available_today - qty_processed_per_product[line.product_id.id]
    #             line.free_qty_today = free_qty_today - qty_processed_per_product[line.product_id.id]
    #             line.virtual_available_at_date = virtual_available_at_date - qty_processed_per_product[line.product_id.id]
    #             # print('Hasan: ', qty_processed_per_product[line.product_id.id])
    #             # print(line.qty_available_today)
    #             # print(line.free_qty_today)
    #             # print(line.virtual_available_at_date)
    #             if line.product_uom and line.product_id.uom_id and line.product_uom != line.product_id.uom_id:
    #                 line.qty_available_today = line.product_id.uom_id._compute_quantity(line.qty_available_today, line.product_uom)
    #                 line.free_qty_today = line.product_id.uom_id._compute_quantity(line.free_qty_today, line.product_uom)
    #                 line.virtual_available_at_date = line.product_id.uom_id._compute_quantity(line.virtual_available_at_date, line.product_uom)
    #             qty_processed_per_product[line.product_id.id] += line.product_uom_qty
    #         treated |= lines
    #     remaining = (self - treated)
    #     remaining.virtual_available_at_date = False
    #     remaining.scheduled_date = False
    #     remaining.free_qty_today = False
    #     remaining.qty_available_today = False
    #     remaining.warehouse_id = False
    #     remaining.shop_id = False
