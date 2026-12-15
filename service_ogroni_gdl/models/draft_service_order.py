import datetime

from odoo import api, fields, models, _, exceptions

class DraftServiceOrder(models.Model):
    _name = "draft.service.order"
    _description = "Draft Service Order"
    _order = 'date_order desc'

    @api.depends('order_line.price_total')
    def _amount_all(self):
        """
        Compute the total amounts of the SO.
        """
        for order in self:
            amount_untaxed = amount_tax = 0.0
            for line in order.order_line:
                amount_untaxed += line.price_subtotal
                amount_tax += line.price_tax
            order.update({
                'amount_untaxed': amount_untaxed,
                'amount_tax': amount_tax,
                'amount_total': amount_untaxed + amount_tax,
            })
    
    def _default_validity_date(self):
        if self.env['ir.config_parameter'].sudo().get_param('sale.use_quotation_validity_days'):
            days = self.env.company.quotation_validity_days
            if days > 0:
                return fields.Date.to_string(datetime.now() + timedelta(days))
        return False
    
    @api.model
    def _get_default_team(self):
        return self.env['crm.team']._get_default_team_id()

    name = fields.Char(string='Draft Service Order')
    partner_id = fields.Many2one('res.partner', string='Customer', help='Customer')
    partner_mobile = fields.Char(string='Mobile', related='partner_id.mobile')
    partner_secondary_mobile = fields.Char(string='Secondary Mobile', related='partner_id.secondary_mobile')
    partner_invoice_id = fields.Many2one('res.partner', string='Invoice Address', help='Invoice Address')
    partner_shipping_id = fields.Many2one('res.partner', string='Delivery Address', help='Deliery Address')
    date_order = fields.Datetime(string='Order Date',  help='Order Date')
    pricelist_id = fields.Many2one(
        'product.pricelist', string='Pricelist', check_company=True, readonly=True, states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
        help="If you change the pricelist, only newly added lines will be affected.")
    validity_date = fields.Date(string='Expiration', readonly=True, copy=False, states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
                                default=_default_validity_date)
    currency_id = fields.Many2one("res.currency", related='pricelist_id.currency_id', string="Currency", readonly=True)
    order_line = fields.One2many('draft.service.order.line', 'order_id', string='Order Lines', copy=True, auto_join=True)
    reference_so = fields.Many2one('sale.order', string='Reference Service Order', ondelete='set null')
    service_order_created = fields.Boolean(string='Service Order Created', default=False)
    warranty_expiry_date = fields.Date(string='Warranty Expiry Date')
    eligible_for_free_service = fields.Boolean(string='Eligible for Free Service', default=True)
    gdl_zone = fields.Many2one('gdl.zone', string='GDL Zone')
    amount_total = fields.Monetary(string='Total', store=True, readonly=True, compute='_amount_all', tracking=4)
    amount_untaxed = fields.Monetary(string='Untaxed Amount', store=True, readonly=True, compute='_amount_all', tracking=5)
    amount_tax = fields.Monetary(string='Taxes', store=True, readonly=True, compute='_amount_all')
    company_id = fields.Many2one('res.company', 'Company', index=True, default=lambda self: self.env.company)
    payment_term_id = fields.Many2one(
        'account.payment.term', string='Payment Terms', check_company=True)
    note = fields.Text('Note')
    user_id = fields.Many2one(
        'res.users', string='Salesperson', index=True, tracking=2, default=lambda self: self.env.user)
    team_id = fields.Many2one(
        'crm.team', 'Sales Team',
        change_default=True, default=_get_default_team, check_company=True)
    source = fields.Selection([
        ('app', 'App'),
        ('erp', 'ERP'),
    ])
    state = fields.Selection([
        ('draft', 'Draft'),
        ('sent', 'Quotation Sent'),
        ('sale', 'Service Order'),
        ('cancel', 'Cancelled'),
    ], string='Order Status', readonly=True, copy=False, store=True, default='draft')
    picking_policy = fields.Selection([
        ('direct', 'As soon as possible'),
        ('one', 'When all products are ready')],
        string='Shipping Policy', readonly=True, default='direct',
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]}
        ,help="If you deliver all products at once, the delivery order will be scheduled based on the greatest "
        "product lead time. Otherwise, it will be based on the shortest.")
    commitment_date = fields.Datetime('Delivery Date',
                                      states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
                                      copy=False, readonly=True,
                                      help="This is the delivery date promised to the customer. "
                                           "If set, the delivery order will be scheduled based on "
                                           "this date rather than product lead times.")

    def service_order_confirm(self):

        # create SO
        so_obj = self.env['sale.order'].sudo()
        so_line_obj = self.env['sale.order.line'].sudo()

        if self.gdl_zone:

            if self.order_line:

                so_vals = {
                    'partner_id': self.partner_id.id,
                    'partner_invoice_id': self.partner_invoice_id.id,
                    'partner_shipping_id': self.partner_shipping_id.id,
                    'date_order': self.date_order,
                    'pricelist_id': self.pricelist_id.id,
                    'warranty_expiry_date': self.warranty_expiry_date,
                    'gdl_zone': self.gdl_zone.id,
                    'eligible_for_free_service': self.eligible_for_free_service,
                    'payment_term_id': self.payment_term_id.id,
                    'so_for': 'service_order',
                    'state': 'draft',
                    
                }

                service_order = so_obj.create(so_vals)

                for line in self.order_line:
                    so_line_vals = {
                            'order_id': service_order.id,
                            'product_id': line.product_id.id,
                            'name': line.product_id.name,
                            'product_uom_qty': line.product_uom_qty,
                            'qty_delivered': line.product_uom_qty,
                            'product_uom': line.product_id.uom_id.id,
                            'price_unit': line.price_unit,
                            'discount': line.discount,
                            'tax_id': line.tax_id
                        }

                    so_line_obj.create(so_line_vals)

                    line.write({'state': 'sale'})

                # update draft service order
                update_so_vals = {
                    'reference_so': service_order.id,
                    'service_order_created': True,
                    'date_order': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'state': 'sale'
                }

                self.write(update_so_vals)
            else:
                raise exceptions.ValidationError(_('Please Select Products, before confirm!!!'))
        else:
                raise exceptions.ValidationError(_('Please Select GDL Zone, before confirm!!!'))

        return True
    
    @api.onchange('partner_id')
    def onchange_partner_id(self):
        # super(SaleOrder, self).onchange_partner_id()

        self.partner_invoice_id = self.partner_id.id
        self.partner_shipping_id = self.partner_id.id
        self.pricelist_id = self.partner_id.property_product_pricelist.id if self.partner_id.property_product_pricelist else None
        self.payment_term_id = self.partner_id.property_payment_term_id.id if self.partner_id.property_payment_term_id else None
    
    def service_order_cancel(self):

        so_vals = {
            'state': 'cancel',
            'service_order_created': False
        }

        self.write(so_vals)

        return True
    
    def service_order_set_to_draft(self):

        so_vals = {
            'state': 'draft',
            'service_order_created': False
        }

        self.write(so_vals)

        return True

    
    @api.model
    def create(self, vals):

        # generate service schedule number
        dso = super(DraftServiceOrder, self).create(vals)
        dso["name"] = "DSO0" + str(dso.id)
        dso["date_order"] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return dso

class DraftServiceOrderLine(models.Model):
    _name = 'draft.service.order.line'
    _description = 'Draft Service Order Line'

    @api.depends('product_uom_qty', 'discount', 'price_unit', 'tax_id')
    def _compute_amount(self):
        """
        Compute the amounts of the SO line.
        """
        for line in self:
            price = line.price_unit * (1 - (line.discount or 0.0) / 100.0)
            taxes = line.tax_id.compute_all(price, line.order_id.currency_id, line.product_uom_qty, product=line.product_id, partner=line.order_id.partner_shipping_id)
            line.update({
                'price_tax': sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),
                'price_total': taxes['total_included'],
                'price_subtotal': taxes['total_excluded'],
            })
            if self.env.context.get('import_file', False) and not self.env.user.user_has_groups('account.group_account_manager'):
                line.tax_id.invalidate_cache(['invoice_repartition_line_ids'], [line.tax_id.id])

    order_id = fields.Many2one('draft.service.order', string='Order Reference', required=True, ondelete='cascade', index=True, copy=False)
    product_id = fields.Many2one(
        'product.product', string='Product', domain="[('state', '=', 'approve'), ('sale_ok', '=', True), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        change_default=True, ondelete='restrict', check_company=True)  # Unrequired company
    product_template_id = fields.Many2one(
        'product.template', string='Product Template',
        related="product_id.product_tmpl_id", domain=[('sale_ok', '=', True)]) 
    name = fields.Text(string='Description')
    price_unit = fields.Float('Unit Price', digits='Product Price', default=0.0)

    price_subtotal = fields.Monetary(compute='_compute_amount', string='Subtotal', readonly=True, store=True)
    price_tax = fields.Float(compute='_compute_amount', string='Total Tax', readonly=True, store=True)
    price_total = fields.Monetary(compute='_compute_amount', string='Total', readonly=True, store=True)
    product_uom_qty = fields.Float(string='Quantity', digits='Product Unit of Measure', default=1.0)
    discount = fields.Float(string='Discount (%)', digits='Discount', default=0.0)
    tax_id = fields.Many2many('account.tax', string='Taxes')

    product_uom = fields.Many2one('uom.uom', string='Unit of Measure')
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id', readonly=True)
    currency_id = fields.Many2one(related='order_id.currency_id', depends=['order_id.currency_id'], store=True, string='Currency', readonly=True)
    company_id = fields.Many2one(related='order_id.company_id', string='Company', store=True, readonly=True, index=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('sent', 'Quotation Sent'),
        ('sale', 'Service Order'),
        ('cancel', 'Cancelled'),
    ], string='Order Status', readonly=True, copy=False, store=True, default='draft')

    @api.onchange('product_id')
    def onchange_product_id(self):
        
        self.name = self.product_id.name
        self.product_uom = self.product_id.uom_id.id
        self.price_unit = self.product_id.list_price
        