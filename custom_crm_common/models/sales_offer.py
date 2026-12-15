from datetime import datetime
from odoo.exceptions import UserError
from odoo import api, fields, models, _
from odoo.addons.helper import validator


class SalesOffer(models.Model):
    _name = "sale.offer"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Sales Offer"
    _order = 'date_order desc, id desc'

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

    @api.model
    def _get_default_team(self):
        return self.env['crm.team']._get_default_team_id()

    name = fields.Char(string='Offer Reference', required=True, copy=False, readonly=True,
                       states={'draft': [('readonly', False)]}, index=True, default=lambda self: _('New'))
    partner_id = fields.Many2one(
        'res.partner', string='Customer', readonly=True,
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
        required=True, change_default=True, index=True, tracking=1, ondelete="restrict",
        domain="[('customer_rank', '>', 0), '|', ('company_id', '=', False), ('company_id', '=', company_id)]")
    partner_mobile = fields.Char(string='Mobile', related='partner_id.mobile')
    partner_secondary_mobile = fields.Char(string='Secondary Mobile', related='partner_id.secondary_mobile')
    partner_balance_amt = fields.Float(string="Balance", related="partner_id.due_amount")
    partner_code = fields.Char(related='partner_id.partner_code')
    partner_invoice_id = fields.Many2one('res.partner', string='Invoice Address', help='Invoice Address')
    partner_shipping_id = fields.Many2one('res.partner', string='Delivery Address', help='Deliery Address')
    date_order = fields.Datetime(string='Order Date', required=True, readonly=True, index=True,
                                 states={'draft': [('readonly', False)], 'sent': [('readonly', False)]}, copy=False,
                                 default=fields.Datetime.now,
                                 help="Creation date of draft/sent orders,\nConfirmation date of confirmed orders.")
    pricelist_id = fields.Many2one(
        'product.pricelist', string='Pricelist', check_company=True, readonly=True,
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
        help="If you change the pricelist, only newly added lines will be affected.")
    currency_id = fields.Many2one("res.currency", related='pricelist_id.currency_id', string="Currency",
                                  readonly=True)
    order_line = fields.One2many('sale.offer.line', 'order_id', string='Order Lines', copy=True,
                                 auto_join=True)
    sale_order_id = fields.Many2one('sale.order', string='Sales Order', ondelete='set null')
    amount_total = fields.Monetary(string='Total', store=True, readonly=True, compute='_amount_all', tracking=4)
    amount_untaxed = fields.Monetary(string='Untaxed Amount', store=True, readonly=True, compute='_amount_all',
                                     tracking=5)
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
    state = fields.Selection([
        ('draft', 'Draft'),
        ('sent', 'Quotation'),
        ('cancel', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, index=True, tracking=3, default='draft')
    picking_policy = fields.Selection([
        ('direct', 'As soon as possible'),
        ('one', 'When all products are ready')],
        string='Shipping Policy', readonly=True, default='direct',
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]}
        , help="If you deliver all products at once, the delivery order will be scheduled based on the greatest "
               "product lead time. Otherwise, it will be based on the shortest.")
    commitment_date = fields.Datetime('Delivery Date',
                                      states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
                                      copy=False, readonly=True,
                                      help="This is the delivery date promised to the customer. "
                                           "If set, the delivery order will be scheduled based on "
                                           "this date rather than product lead times.")
    customer_reference_id = fields.Many2one('res.users', string='Customer Reference')
    shop_id = fields.Many2one("stock.location", string='Branch Location',
                              default=lambda self: self.env.user.work_location_id,
                              domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")
    opportunity_id = fields.Many2one(
        'crm.lead', string='Opportunity', check_company=True,
        domain="[('type', '=', 'opportunity'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]")

    def unlink(self):
        for rec in self:
            if any(rec.filtered(lambda rec: rec.state not in ('draft'))):
                raise UserError(_('%s can be deleted in draft state.') % rec.name)
        return super(SalesOffer, self).unlink()

    @api.onchange('customer_reference_id')
    def _onchange_customer_reference_id(self):
        if self.customer_reference_id:
            partner_ids = self.env['res.partner'].search([('reference_id', '=', self.customer_reference_id.id)]).ids
            if partner_ids:
                return {'domain': {'partner_id': [('id', 'in', partner_ids)]}, 'value': {'partner_id': None}}
            else:
                return {'domain': {'partner_id': []}, 'value': {'partner_id': None}}
        else:
            return {'domain': {'partner_id': []}, 'value': {'partner_id': None}}

    @api.onchange('partner_id')
    def _onchange_partner_id_on_customer_reference_id(self):
        if self.partner_id:
            if self.partner_id.reference_id:
                self.customer_reference_id = self.partner_id.reference_id.id
            else:
                self.customer_reference_id = None

    @api.onchange('user_id')
    def _onchange_shop_location_domain(self):
        for rec in self:
            if rec.user_id.work_location_id:
                return {'domain': {'shop_id': [('id', '=', rec.user_id.work_location_id.id)]},
                        'value': {'shop_id': rec.user_id.work_location_id}}
            else:
                return {'domain': {'shop_id': [('usage', '=', 'internal'), ('state', '=', 'done')]},
                        'value': {'shop_id': False}}

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        self.partner_invoice_id = self.partner_id.id
        self.partner_shipping_id = self.partner_id.id
        self.pricelist_id = self.partner_id.property_product_pricelist.id if self.partner_id.property_product_pricelist else None
        self.payment_term_id = self.partner_id.property_payment_term_id.id if self.partner_id.property_payment_term_id else None

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            seq_date = None
            if 'date_order' in vals:
                seq_date = fields.Datetime.context_timestamp(self, fields.Datetime.to_datetime(vals['date_order']))
            if 'company_id' in vals:
                vals['name'] = self.env['ir.sequence'].with_context(force_company=vals['company_id']).next_by_code(
                    'sale.offer', sequence_date=seq_date) or _('New')
            else:
                vals['name'] = self.env['ir.sequence'].next_by_code('sale.offer', sequence_date=seq_date) or _('New')
        if vals.get('date_order'):
            vals["date_order"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        return super(SalesOffer, self).create(vals)

    def action_create_quotation(self):
        for rec in self:
            sale_order_obj = self.env['sale.order'].create({
                'sales_offer_id': rec.id,
                'partner_id': rec.partner_id.id,
                'partner_mobile': rec.partner_mobile,
                'partner_secondary_mobile': rec.partner_secondary_mobile,
                'partner_code': rec.partner_code,
                'partner_balance_amt': rec.partner_balance_amt,
                'partner_invoice_id': rec.partner_invoice_id.id,
                'partner_shipping_id': rec.partner_shipping_id.id,
                'date_order': rec.date_order,
                'note': rec.note,
                'picking_policy': rec.picking_policy,
                'commitment_date': rec.commitment_date,
                'customer_reference_id': rec.customer_reference_id.id,
                'shop_id': rec.shop_id.id,
                'user_id': rec.user_id.id,
                'team_id': rec.team_id.id,
                'opportunity_id': rec.opportunity_id.id,
                'pricelist_id': rec.pricelist_id.id,
                'company_id': rec.company_id.id,
                'currency_id': rec.currency_id.id,
                'payment_term_id': rec.payment_term_id.id,
                'amount_untaxed': rec.amount_untaxed,
                'amount_tax': rec.amount_tax,
                'amount_total': rec.amount_total,
                'state': 'draft',
            })
            for line in rec.order_line:
                sale_order_line_obj = self.env['sale.order.line'].create({
                    'order_id': sale_order_obj.id,
                    'product_id': line.product_id.id,
                    'name': line.name,
                    'price_unit': line.price_unit,
                    'cost_price': line.product_id.standard_price,
                    'other_cost_price': line.product_id.other_cost,
                    'cost_rate': line.product_id.standard_price + line.product_id.other_cost,
                    'product_uom_qty': line.product_uom_qty,
                    'product_uom': line.product_uom.id,
                    'price_subtotal': line.price_subtotal,
                    'price_tax': line.price_tax,
                    'price_total': line.price_total,
                    'currency_id': line.currency_id.id,
                    'company_id': line.company_id.id,
                    'state': sale_order_obj.state,
                })
            sale_order_obj.action_check_availability()
            rec.sale_order_id = sale_order_obj.id
            rec.state = 'sent'

    def action_cancel(self):
        self.state = 'cancel'

    def _find_sales_offer_mail_template(self, force_confirmation_template=False):
        template_id = False

        if force_confirmation_template or (self.state == 'sent'):
            template_id = int(self.env['ir.config_parameter'].sudo().get_param(
                'custom_crm_common.default_sales_offer_confirmation_template'))

    def action_crm_quotation_send(self):
        ''' Opens a wizard to compose an email, with relevant mail template loaded by default '''
        self.ensure_one()
        template_id = self._find_sales_offer_mail_template()
        lang = self.env.context.get('lang')
        template = self.env['mail.template'].browse(template_id)
        partner_id = [self.partner_id.id]
        if template.lang:
            lang = template._render_template(template.lang, 'sale.offer', self.ids[0])
        ctx = {
            'default_model': 'sale.offer',
            'default_res_id': self.ids[0],
            'default_use_template': bool(template_id),
            'default_template_id': template_id,
            'default_composition_mode': 'comment',
            'default_partner_ids': partner_id,
            'mark_so_as_sent': True,
            'force_email': True,
            'model_description': self.with_context(lang=lang),
        }
        return {
            "name": "Send Mail",
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(False, 'form')],
            'view_id': False,
            'target': 'new',
            'context': ctx,
        }


class SalesOfferLine(models.Model):
    _name = 'sale.offer.line'
    _description = 'Sales Offer Line'
    _order = 'order_id, id'

    @api.depends('product_uom_qty', 'discount', 'price_unit', 'tax_id')
    def _compute_amount(self):
        """
        Compute the amounts of the SO line.
        """
        for line in self:
            price = line.price_unit * (1 - (line.discount or 0.0) / 100.0)
            taxes = line.tax_id.compute_all(price, line.order_id.currency_id, line.product_uom_qty,
                                            product=line.product_id, partner=line.order_id.partner_shipping_id)
            line.update({
                'price_tax': sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),
                'price_total': taxes['total_included'],
                'price_subtotal': taxes['total_excluded'],
            })
            if self.env.context.get('import_file', False) and not self.env.user.user_has_groups(
                    'account.group_account_manager'):
                line.tax_id.invalidate_cache(['invoice_repartition_line_ids'], [line.tax_id.id])

    order_id = fields.Many2one('sale.offer', string='Sales Offer', required=True, ondelete='cascade',
                               index=True, copy=False)
    product_id = fields.Many2one(
        'product.product', string='Product',
        domain="[('state', '=', 'approve'), ('sale_ok', '=', True), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        change_default=True, ondelete='restrict', check_company=True)
    product_template_id = fields.Many2one(
        'product.template', string='Product Template',
        related="product_id.product_tmpl_id", domain=[('sale_ok', '=', True)])
    name = fields.Text(string='Description')
    price_unit = fields.Float('Unit Price', digits='Product Price', default=0.0)

    price_subtotal = fields.Monetary(compute='_compute_amount', string='Subtotal', readonly=True, store=True)
    price_tax = fields.Float(compute='_compute_amount', string='Total Tax', readonly=True, store=True)
    price_total = fields.Monetary(compute='_compute_amount', string='Total', readonly=True, store=True)
    product_uom_qty = fields.Float(string='Quantity', digits='Product Unit of Measure', required=True, default=1.0)
    discount = fields.Float(string='Discount (%)', digits='Discount', default=0.0)
    tax_id = fields.Many2many('account.tax', string='Taxes')

    product_uom = fields.Many2one('uom.uom', string='Unit of Measure')
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id', readonly=True)
    currency_id = fields.Many2one(related='order_id.currency_id', depends=['order_id.currency_id'], store=True,
                                  string='Currency', readonly=True)
    company_id = fields.Many2one(related='order_id.company_id', string='Company', store=True, readonly=True,
                                 index=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('sent', 'Quotation'),
        ('cancel', 'Cancelled'),
    ], related='order_id.state', string='Order Status', readonly=True, copy=False, store=True, default='draft')

    @api.onchange('product_id')
    def _onchange_product_id(self):
        self.name = self.product_id.name
        self.product_uom = self.product_id.uom_id.id
        self.price_unit = self.product_id.list_price

    @api.constrains('product_id')
    def _check_unique_constraint(self):
        """ Check unique name """
        for rec in self:
            msg = "%s" % rec.product_id.display_name
            envobj = self.env['sale.offer.line']
            conditionlist = [('order_id', '=', rec.order_id.id), ('product_id', '=', rec.product_id.id)]

            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    @api.onchange('product_uom_qty')
    def _onchange_product_uom_qty(self):
        for rec in self:
            if rec.product_uom_qty < 0:
                raise UserError(_("'%s' quantity cannot be less than zero.") % rec.product_id.name)

    @api.onchange('price_unit')
    def _onchange_price_unit(self):
        for rec in self:
            if rec.price_unit < 0:
                raise UserError(_("'%s' quantity cannot be less than zero.") % rec.product_id.name)

    @api.onchange('product_id', 'price_unit', 'product_uom', 'product_uom_qty', 'tax_id')
    def _onchange_discount(self):
        if not (self.product_id and self.product_uom and
                self.order_id.partner_id and self.order_id.pricelist_id and
                self.order_id.pricelist_id.discount_policy == 'without_discount' and
                self.env.user.has_group('product.group_discount_per_so_line')):
            return

        self.discount = 0.0
        product = self.product_id.with_context(
            lang=self.order_id.partner_id.lang,
            partner=self.order_id.partner_id,
            quantity=self.product_uom_qty,
            date=self.order_id.date_order,
            pricelist=self.order_id.pricelist_id.id,
            uom=self.product_uom.id,
            fiscal_position=self.env.context.get('fiscal_position')
        )

        product_context = dict(self.env.context, partner_id=self.order_id.partner_id.id, date=self.order_id.date_order,
                               uom=self.product_uom.id)

        price, rule_id = self.order_id.pricelist_id.with_context(product_context).get_product_price_rule(
            self.product_id, self.product_uom_qty or 1.0, self.order_id.partner_id)
        new_list_price, currency = self.with_context(product_context)._get_real_price_currency(product, rule_id,
                                                                                               self.product_uom_qty,
                                                                                               self.product_uom,
                                                                                               self.order_id.pricelist_id.id)

        if new_list_price != 0:
            if self.order_id.pricelist_id.currency_id != currency:
                # we need new_list_price in the same currency as price, which is in the SO's pricelist's currency
                new_list_price = currency._convert(
                    new_list_price, self.order_id.pricelist_id.currency_id,
                    self.order_id.company_id or self.env.company, self.order_id.date_order or fields.Date.today())
            discount = (new_list_price - price) / new_list_price * 100
            if (discount > 0 and new_list_price > 0) or (discount < 0 and new_list_price < 0):
                self.discount = discount
