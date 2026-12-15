from odoo import api, fields, models, _


class InheritedCrmLeadInheritCustomCrmCommon(models.Model):
    _inherit = "crm.lead"
    _description = "Inherited CRM Lead Inherit Custom CRM Common"

    expected_profit = fields.Float(string='Expected Profit')
    expected_product_ids = fields.Many2many('product.product', string='Expected Products', domain="[('state', '=', 'approve'), ('product_group', '=', 'product')]")
    # using_product_ids = fields.Many2many('product.product', string='Using Products', domain="[('state', '=', 'approve'), ('product_group', '=', 'product')]")
    using_product_ids = fields.Many2many(comodel_name='product.product',
                     relation='crm_lead_product_rel',
                     column1='crm_lead_id',
                     column2='using_product_id', string="Using Products",
                     domain="[('state', '=', 'approve'), ('product_group', '=', 'product')]")
    using_products = fields.Text(string='Using Products')

    details = fields.Text(string='Details')
    location = fields.Char(string='Location')
    check_in_time = fields.Datetime(string='Check In Time')
    check_out_time = fields.Datetime(string='Check Out Time')
    representative_id = fields.Many2one('hr.employee', string='Representative Name')
    remarks = fields.Text(string='Remarks by GM, Sales')
    sales_offer_id = fields.Many2one('sale.offer', string='Sales Offer', ondelete='restrict')
    is_approved = fields.Boolean(string='Is Approved', default=False)
    visit_image1 = fields.Image(required=False, string='Visit Picture')
    visit_address = fields.Char(string='Visit address')
    visit_type_id = fields.Many2one('crm.type.settings', string='Visit Type', ondelete='restrict')
    next_schedule = fields.Date(string='Next Schedule Date')

    def action_approved(self):
        self.is_approved = True

    @api.onchange('partner_id')
    def onchange_partner_id_email_phone(self):
        if self.partner_id.email:
            self.email_from = self.partner_id.email
        if self.partner_id.mobile:
            self.phone = self.partner_id.mobile

    def action_sales_offer_new(self):
        order_lines = []

        if self.expected_product_ids:
            for rec in self.expected_product_ids:
                vals = {
                    'product_id': rec.id,
                    'product_template_id': rec.product_tmpl_id.id,
                    'name': rec.name,
                    'product_uom_qty': 1,
                    'product_uom': rec.uom_id.id,
                    'price_unit': rec.list_price,
                    'tax_id': None,
                    'currency_id': self.company_currency.id,
                    'company_id': self.company_id.id,
                    'price_total': 1 * rec.list_price
                }
                price = vals['price_unit'] * (1 - 0.0 / 100.0)
                taxes = self.env['account.tax'].compute_all(price, self.company_currency, vals['product_uom_qty'],
                                                product=rec, partner=self.partner_id)
                vals.update({
                    'price_tax': sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),
                    'price_total': taxes['total_included'],
                    'price_subtotal': taxes['total_excluded'],
                })
                order_lines.append((0, 0, vals))

        sale_offer_obj = self.env['sale.offer'].create({
            'opportunity_id': self.id,
            'customer_reference_id': self.partner_id.reference_id.id,
            'partner_id': self.partner_id.id,
            'partner_invoice_id': self.partner_id.id,
            'partner_shipping_id': self.partner_id.id,
            'pricelist_id': self.partner_id.property_product_pricelist.id if self.partner_id.property_product_pricelist else None,
            'payment_term_id': self.partner_id.property_payment_term_id.id if self.partner_id.property_payment_term_id else None,
            'team_id': self.team_id.id,
            'user_id': self.user_id.id,
            'shop_id': self.user_id.work_location_id.id,
            'company_id': self.company_id.id or self.env.company.id,
            'order_line': order_lines
        })

        self.sales_offer_id = sale_offer_obj.id

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.offer',
            'view_mode': 'form',
            'view_type': 'form',
            'res_id': self.sales_offer_id.id,
        }


