from odoo import api, exceptions, fields, models, _
from odoo.exceptions import ValidationError
import datetime
from odoo.addons.helper import validator


class AddPurchaseProductWizard(models.TransientModel):
    _name = "purchase.product.add.wizard"
    _description = "purchase.product.add.wizard"

    product_temp_id = fields.Many2one('product.template', 'Product')
    product_uom_id = fields.Many2one('uom.uom', related='product_temp_id.uom_po_id', string='UoM')
    price_unit = fields.Float(digits=(10, 2), string='Cost Price', required=True)
    product_total_qty = fields.Float(string='Total Qty', required=True)
    product_line_ids = fields.One2many('purchase.product.line.wizard', 'master_record_id', string="Product Variant Line")
    product_store_ids = fields.One2many('purchase.product.store.wizard', 'master_record_id', string="Product Store Line")
    taxes_id = fields.Many2many('account.tax', string='Taxes',
                                domain=['|', ('active', '=', False), ('active', '=', True)])
    date_planned = fields.Date(string='Scheduled Date', required=True, index=True)

    from_value = fields.Float('From Value', default=1.00)
    total_discount = fields.Float('Total Discount')
    from_uom_id = fields.Many2one('uom.uom', string='From UoM')
    previous_purchase_price = fields.Float(string='Last Purchase Price')
    # global_discount = fields.Float(string="Global Disc.", default=0.000)

    @api.model
    def default_get(self, fields):
        res = super(AddPurchaseProductWizard, self).default_get(fields)
        po_obj = self.env[self._context['active_model']].browse(self._context['active_id'])
        if po_obj:
            date_planned = (po_obj.date_order + datetime.timedelta(days=2)).strftime("%Y-%m-%d")
            res.update({'date_planned': date_planned})
        return res

    # @api.onchange('global_discount')
    # def onchange_global_discount(self):
    #     if self.global_discount:
    #         per_product_dis = self.global_discount / len(self.order_line)
    #         for rec in self.product_line_ids:
    #             rec.fixed_discount = rec.fixed_discount + per_product_dis
    #             rec._onchange_fixed_discount()


    @api.constrains('price_unit')
    def _check_negative(self):
        if self.price_unit < 0.0:
            raise exceptions.ValidationError(_('Unit Price should be positive number!'))

    @api.onchange('po_id.partner_id', 'product_id')
    def _onchange_previous_purchase_price(self):
        for rec in self:
            purchase_order_line_obj = self.env['purchase.order.line'].search(
                [('order_id.state', '=', 'done'), ('product_id', '=', rec.product_id.id)], order='id desc', limit=1)
            if purchase_order_line_obj:
                rec.previous_purchase_price = purchase_order_line_obj['price_unit']
            else:
                rec.previous_purchase_price = 0.00

    @api.onchange('product_temp_id')
    def onchange_article(self):
        if self.product_line_ids:
            self.product_line_ids.unlink()

        if self.product_temp_id:
            active_id = self.env.context.get('active_id', False)
            purchase_id = self.env['purchase.order'].browse(active_id)
            product_rows = self.env['product.product'].search([('product_tmpl_id', '=', self.product_temp_id.id)],
                                                              order='id')
            self.price_unit = product_rows[0].standard_price

            purchase_order_line_obj = self.env['purchase.order.line'].search(
                [('order_id.state', '=', 'done'), ('product_id.product_tmpl_id', '=', self.product_temp_id.id)], order='id desc', limit=1)
            if purchase_order_line_obj:
                self.previous_purchase_price = purchase_order_line_obj.price_unit
            else:
                self.previous_purchase_price = 0.00

            # Auto add Lines
            # product_lines = []               
            # for rec in product_rows:
            #     prod_dict = {
            #             'product_id': rec.id,
            #             'attr_val':rec.display_name or rec.barcode,
            #         }    
            #     product_lines.append((0,0,prod_dict))
            #
            # self.update({
            #     'product_line_ids': product_lines,
            # })

    @api.onchange('from_uom_id', 'from_value')
    def _onchange_uom_value(self):
        if self.from_value < 0:
            raise exceptions.ValidationError(_('To value should be positive number!'))
        if self.from_uom_id:
            uom_conv_rate = self.env['uom.conversion.rate'].sudo().search(
                [('from_uom_id', '=', self.from_uom_id.id), ('to_uom_id', '=', self.product_uom_id.id)], limit=1)
            if uom_conv_rate:
                self.product_total_qty = self.from_value * uom_conv_rate.to_value

    def save_purchase_product_line(self):
        if self.product_store_ids:  # and self.product_line_ids
            # if self.product_total_qty <= 0:
            #     raise exceptions.ValidationError(_('Total Qty. must be greater than zero!'))

            purchase_id = self.env.context.get('active_id', False)
            purchase_order_obj = self.env['purchase.order'].browse(purchase_id)
            purchase_order_line_obj = self.env['purchase.order.line']
            product_order_line_tmp_obj = self.env['product.order.line']
            product_order_line_var_obj = self.env['product.order.line.variants']

            # exist_article_order_line = product_order_line_tmp_obj.search(
            #     [('order_id', '=', purchase_id), ('product_temp_id', '=', self.product_temp_id.id)], limit=1)
            # if exist_article_order_line.exists():
            #     raise exceptions.ValidationError(
            #         "This product (%s) is already exist in your selected purchase order line. So you can update this product from your purchase order line." % self.product_temp_id.name)

            save_pro_var_list = []
            product_total_qty = 0
            product_cost_price = self.price_unit
            date_planned = self.date_planned

            product_uom = ""
            var_qty_desc = ""
            # -----------Tax
            tax_ids = []
            if self.taxes_id:
                for tax_line in self.taxes_id:
                    tax_ids.append(tax_line.id)
            # --------

            is_line_flag = False
            for line in self.product_store_ids:
                # attr_val = line.product_id.display_name or line.product_id.barcode
                attr_name = ",".join([ptav.name for ptav in line.product_id.product_template_attribute_value_ids])
                if attr_name:
                    attr_val = '(' + attr_name + ')'
                else:
                    attr_val = '(' + line.product_id.display_name + ')'

                save_pro_var_list.append(
                    {'product_id': line.product_id.id, 'attr_val': attr_val, 'price_unit': line.price_unit,
                     'sale_price': line.sale_price, 'product_qty': line.prod_qty, 'is_bonus': line.is_bonus,
                     'discount': line.discount, 'fixed_discount': line.fixed_discount}
                )
                if line.prod_qty > 0:
                    is_line_flag = True
                    if var_qty_desc == "":
                        var_qty_desc = str(attr_val) + ':' + str(line.prod_qty)
                    else:
                        var_qty_desc += ', ' + str(attr_val) + ':' + str(line.prod_qty)

            if is_line_flag:
                # ================== Insert statement for two tables (loop: save_pro_var_list)
                for line in save_pro_var_list:
                    if line['product_qty'] > 0:
                        prod_id = self.env['product.product'].browse(line['product_id'])
                        # product_lang = prod_id.with_context({
                        #                         'lang': purchase_order_obj.partner_id.lang,
                        #                         'partner_id': purchase_order_obj.partner_id.id,
                        #                             })

                        product_total_qty = product_total_qty + line['product_qty']
                        product_uom = prod_id.uom_po_id.id or prod_id.uom_id.id
                        res = {
                            'order_id': purchase_order_obj.id,
                            'product_id': prod_id.id,
                            'price_unit': line['price_unit'] or product_cost_price,
                            'product_qty': line['product_qty'],
                            'product_uom': product_uom,
                            'name': '',  # product_lang.display_name,
                            'taxes_id': [(6, 0, tax_ids)],
                            'date_planned': date_planned,
                            'discount': line['discount'],
                            'fixed_discount': line['fixed_discount'],
                            'is_bonus_product': line['is_bonus'],
                        }
                        purchase_order_line_obj.create(res)
                # -----------
            else:
                product_total_qty = self.product_total_qty

            # ================== Insert statement for product order line
            pro_ids = []
            for rec in self.product_store_ids:
                exist_article_order_line = product_order_line_tmp_obj.search(
                    [('order_id', '=', purchase_id), ('product_temp_id', '=', rec.product_temp_id.id)], limit=1)
                if not exist_article_order_line:
                    if rec.product_temp_id.id not in pro_ids:
                        wiz_obj = self.env['purchase.product.store.wizard'].search(
                            [('master_record_id', '=', self.id), ('product_temp_id', '=', rec.product_temp_id.id)])
                        product_total_qty_s = sum(wiz_obj.mapped('prod_qty'))
                        price_subtotal = product_total_qty * product_cost_price
                        pt_name = rec.product_temp_id.name
                        pt_uom = rec.product_temp_id.uom_id.id
                        pt_res = {
                            'order_id': purchase_order_obj.id,
                            'name': pt_name,
                            'product_temp_id': rec.product_temp_id.id,
                            'price_unit': rec.price_unit,
                            'product_variant_qty': str(rec.var_qty_desc),
                            'product_uom': pt_uom,
                            'product_total_qty': product_total_qty_s,
                            'taxes_id': [(6, 0, tax_ids)],
                            'price_subtotal': price_subtotal,
                            'date_planned': rec.date_planned,
                            'from_value': rec.from_value,
                            'from_uom_id': rec.from_uom_id.id,
                        }
                        product_order_line_id = product_order_line_tmp_obj.create(pt_res)
                        pro_ids.append(rec.product_temp_id.id)
            # ================== Insert statement for article order line var
                        for var_line in wiz_obj:
                            res = {
                                'product_order_line_id': product_order_line_id.id,
                                'product_id': var_line.product_id.id,
                                'attr_val': var_line.var_qty_desc,
                                'price_unit': var_line.price_unit,
                                'sale_price': var_line.sale_price,
                                'prod_qty': var_line.prod_qty
                            }
                            product_order_line_var_obj.create(res)
            # else:
            # raise exceptions.ValidationError("Product quantity is empty.")
        else:
            raise exceptions.ValidationError("This Product variant is not available.")

        # return {
        #     'name': _('Add Product'),
        #     'context': self.env.context,
        #     'view_type': 'form',
        #     'view_mode': 'form',
        #     'res_model': 'purchase.product.add.wizard',
        #     'type': 'ir.actions.act_window',
        #     'target': 'new',
        # }

    def check_barcode(self):
        line_val_list = []
        if not self.product_line_ids:
            raise exceptions.ValidationError("Product variant is missing.")
        var_qty_desc = ''
        product_total_qty = 0
        for row in self.product_line_ids:
            if not row.is_bonus:
                if row.price_unit < 1:
                    raise exceptions.ValidationError("Price Unit can not be less than 1.")
            product_total_qty = product_total_qty + row.prod_qty
            attr_name = ",".join([ptav.name for ptav in row.product_id.product_template_attribute_value_ids])
            if attr_name:
                attr_val = '(' + attr_name + ')'
            else:
                attr_val = '(' + row.product_id.display_name + ')'
            if row.prod_qty > 0:
                is_line_flag = True
                if var_qty_desc == "":
                    var_qty_desc = str(attr_val) + ':' + str(row.prod_qty)
                else:
                    var_qty_desc += ', ' + str(attr_val) + ':' + str(row.prod_qty)

            tax_ids = []
            if self.taxes_id:
                for tax_line in self.taxes_id:
                    tax_ids.append(tax_line.id)

            line_val_list.append((0, 0, {'master_record_id': row.id,
                                 'product_id': row.product_id.id,
                                 'product_uom_id': row.product_uom_id.id,
                                 'price_unit': row.price_unit,
                                 'sale_price': row.sale_price,
                                 'prod_qty': row.prod_qty,
                                 'product_total_qty': product_total_qty,
                                 'var_qty_desc': var_qty_desc,
                                 'available_stock': row.available_stock,
                                 'date_planned': self.date_planned,
                                 'from_value': self.from_value,
                                 'from_uom_id': self.from_uom_id.id,
                                 'product_temp_id': self.product_temp_id.id,
                                 'taxes_id': [(6, 0, tax_ids)],
                                 'is_bonus': row.is_bonus,
                                 'discount': row.discount,
                                 'fixed_discount': row.fixed_discount,
                                 }))

        self.write({
            'product_store_ids': line_val_list,
        })
        # print(self.product_store_ids)

        self.product_line_ids = None
        self.product_uom_id = None
        self.price_unit = 0
        self.product_total_qty = 0
        self.taxes_id = None
        self.previous_purchase_price = 0
        self.product_temp_id = None
        self.from_value = 0
        self.from_uom_id = None
        # self.date_planned = None

        return {
            'name': _('Add Product'),
            'context': self.env.context,
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'purchase.product.add.wizard',
            'res_id': self.id,
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }
        #
        # return {
        #     'name': _('PO Cost Distribution'),
        #     'context': self.env.context,
        #     'view_type': 'form',
        #     'view_mode': 'form',
        #     'res_model': 'po.cost.distribution.wizard',
        #     'res_id': self.id,
        #     'view_id': False,
        #     'type': 'ir.actions.act_window',
        #     'target': 'new',
        # }


class AddPurchaseProductLineWizard(models.TransientModel):
    _name = "purchase.product.line.wizard"
    _description = "purchase.product.line.wizard"

    master_record_id = fields.Many2one("purchase.product.add.wizard")
    product_id = fields.Many2one('product.product', required=True)
    product_uom_id = fields.Many2one('uom.uom', related='product_id.uom_po_id', string='UoM', required=True)
    price_unit = fields.Float(digits=(10, 2), string='Cost Price', default=0)
    sale_price = fields.Float(digits=(10, 2), string='Sale Price', default=0)
    prod_qty = fields.Float(string="Quantity", required=True)
    attr_id = fields.Char()
    attr_val = fields.Char()
    is_bonus = fields.Boolean()
    available_stock = fields.Float(string='On Hand Stock', digits='Product Unit of Measure')
    fixed_discount = fields.Float(string="Fixed Disc.", digits="Product Price", default=0.000)
    discount = fields.Float(string='% Disc.', digits=(16, 4), default=0.0)
    subtotal = fields.Float(string='Subtotal',digits=(16, 4),  default=0.0)
    net_total = fields.Float(string='Net Total',digits=(16, 4), default=0.0)

    @api.onchange("price_unit", 'prod_qty')
    def _onchange_prod_qty(self):
        for line in self:
            subtotal = self.price_unit * self.prod_qty
            if not line.discount:
                net_total = self.price_unit * self.prod_qty
            else:
                net_total = (self.price_unit * self.prod_qty) - self.discount
            line.subtotal = subtotal
            line.net_total = net_total

    @api.onchange("discount")
    def _onchange_discount(self):
        for line in self:
            if line.discount != 0:
                if self.discount > 99:
                    raise exceptions.ValidationError(_("Discount can't be 100%!"))
                self.fixed_discount = 0.0
                fixed_discount = (line.price_unit * line.prod_qty) * (line.discount / 100.0)
                line.update({"fixed_discount": fixed_discount})
            if line.discount == 0:
                fixed_discount = 0.000
                line.update({"fixed_discount": fixed_discount})
            self.net_total = self.subtotal - self.fixed_discount

    @api.onchange("fixed_discount")
    def _onchange_fixed_discount(self):
        for line in self:
            if line.fixed_discount != 0:
                if line.fixed_discount > line.subtotal:
                    raise exceptions.ValidationError(_("Discount can't be greater than Subtotal!"))
                self.discount = 0.0
                discount = ((self.prod_qty * self.price_unit) - ((self.prod_qty * self.price_unit) - self.fixed_discount)) / (self.prod_qty * self.price_unit) * 100 or 0.0
                line.update({"discount": discount})
            if line.fixed_discount == 0:
                discount = 0.0
                line.update({"discount": discount})
            self.net_total = self.subtotal - self.fixed_discount

    @api.onchange('product_id')
    def onchange_article(self):
        for rec in self:
            if rec.product_id:
                rec.price_unit = rec.product_id.standard_price
                rec.sale_price = rec.product_id.list_price
                rec.attr_val = rec.product_id.display_name
                location_id = self.env['stock.warehouse'].search([('company_id', '=', self.env.user.company_id.id)], limit=1).lot_stock_id
                available_stock = rec.product_id.with_context({'location': location_id.id}).qty_available
                rec.available_stock = available_stock

    # @api.onchange("prod_qty")
    # def _onchange_product_quantity_value(self):
    #     length = 5
    #     if len(str(self.prod_qty)) > length:
    #         field_name = "'%s' Quantity" % self.product_id.name
    #         prod_qty = self.prod_qty
    #         self.prod_qty = validator._check_integer(self, prod_qty, length)
    #         return validator._get_number_length_warning_msg(self, field_name, length)

    @api.constrains('prod_qty')
    def _check_positive_prod_qty(self):
        for rec in self:
            msg = '"%s" Quantity should be positive number!' % rec.product_id.display_name
            envobj = self.env['purchase.product.line.wizard']
            conditionlist = [('master_record_id.id', '=', rec.master_record_id.id),
                             ('product_id', '=', rec.product_id.id), ('prod_qty', '<=', 0)]
            records = envobj.search(conditionlist)
            if records:
                raise exceptions.ValidationError(msg)

    @api.constrains('price_unit', 'sale_price')
    def _check_cost_and_sale_price(self):
        for rec in self:
            msg = "'%s' cost price (%s) is greater than sale price (%s)!" % (rec.product_id.name, rec.price_unit, rec.sale_price)
            envobj = self.env['purchase.product.line.wizard']
            if not rec.product_id.sale_ok:
                continue
            conditionlist = [('master_record_id.id', '=', rec.master_record_id.id),
                             ('product_id', '=', rec.product_id.id), ('price_unit', '>', rec.sale_price)]
            records = envobj.search(conditionlist)
            if records:
                raise exceptions.ValidationError(msg)

    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):
        for rec in self:
            msg = 'Product "%s"' % rec.product_id.name
            envobj = self.env['purchase.product.line.wizard']
            conditionlist = [('master_record_id.id', '=', rec.master_record_id.id),
                             ('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)


class PurchaseProductStoreWizard(models.TransientModel):
    _name = "purchase.product.store.wizard"
    _description = "purchase.product.store.wizard"

    master_record_id = fields.Many2one("purchase.product.add.wizard")
    product_id = fields.Many2one('product.product', required=True)
    product_uom_id = fields.Many2one('uom.uom', related='product_id.uom_po_id', string='UoM', required=True)
    price_unit = fields.Float(digits=(10, 2), string='Cost Price', default=0)
    sale_price = fields.Float(digits=(10, 2), string='Sale Price', default=0)

    product_temp_id = fields.Many2one('product.template', 'Product')
    head_price_unit = fields.Float(digits=(10, 2), string='Sale Price', default=0)
    var_qty_desc = fields.Char()
    product_total_qty = fields.Float()
    taxes_id = fields.Many2many('account.tax', string='Taxes',
                                domain=['|', ('active', '=', False), ('active', '=', True)])
    date_planned = fields.Date(string='Scheduled Date')
    from_value = fields.Float('From Value', default=1.00)
    from_uom_id = fields.Many2one('uom.uom', string='From UoM')

    prod_qty = fields.Float(string="Quantity", required=True)
    attr_id = fields.Char()
    attr_val = fields.Char()
    available_stock = fields.Float(string='On Hand Stock', digits='Product Unit of Measure')
    is_bonus = fields.Boolean()
    fixed_discount = fields.Float(string="Fixed Disc.", digits=(16, 4))
    discount = fields.Float(string='% Disc.', digits=(16, 4))

    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):
        for rec in self:
            msg = 'Product "%s"' % rec.product_id.name
            envobj = self.env['purchase.product.store.wizard']
            conditionlist = [('master_record_id.id', '=', rec.master_record_id.id),
                             ('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)