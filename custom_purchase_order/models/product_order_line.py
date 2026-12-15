from odoo import api, exceptions, fields, models, _
import datetime
import odoo.addons.decimal_precision as dp


class ProductOrderLine(models.Model):
    _name = "product.order.line"
    _description = "product.order.line"
    
    order_id = fields.Many2one('purchase.order', string='Order Reference', index=True, required=True, ondelete='cascade')
    is_pre_confirmed = fields.Boolean(default=False, string="PO Confirmed?", copy=False, related="order_id.is_pre_confirmed")
    
    product_temp_id = fields.Many2one('product.template', string='Product', required=True)
    name = fields.Char(string='Product', required=True)
    product_variant_qty = fields.Char(string='Variants: Qty', required=True, readonly=True)
    product_total_qty = fields.Float(string='Total Qty', required=True)
    date_planned = fields.Date(string='Scheduled Date', required=True, index=True)
    taxes_id = fields.Many2many('account.tax', string='Taxes', domain=['|', ('active', '=', False), ('active', '=', True)])
    price_unit = fields.Float(string='Unit Price', required=True, digits=dp.get_precision('Product Price'))
    price_subtotal = fields.Monetary(compute='_compute_amount', string='Subtotal', store=True)
    price_total = fields.Monetary(compute='_compute_amount', string='Total', store=True)
    price_tax = fields.Monetary(compute='_compute_amount', string='Tax', store=True)
    currency_id = fields.Many2one(string='Currency', related='order_id.currency_id', store=True, readonly=True) #
    product_uom = fields.Many2one('uom.uom', string='UoM')
    account_analytic_id = fields.Many2one('account.analytic.account', string='Analytic Account')
    analytic_tag_ids = fields.Many2many('account.analytic.tag', string='Analytic Tags')
    from_value = fields.Float('From Value', default=1.00)
    from_uom_id = fields.Many2one('uom.uom', string='From UoM')

    product_order_line_variants = fields.One2many('product.order.line.variants', 'product_order_line_id', string='Product Order line Variants', copy=True)

    @api.onchange('from_uom_id', 'from_value')
    def _onchange_uom_value(self):
        if self.from_uom_id:
            uom_conv_rate = self.env['uom.conversion.rate'].sudo().search([('from_uom_id', '=', self.from_uom_id.id), ('to_uom_id', '=', self.product_uom.id)], limit=1)
            if uom_conv_rate:
                self.product_total_qty = self.from_value * uom_conv_rate.to_value

    def add_new_varients(self):
        po_line_obj = self.env['product.order.line.variants']
        product_rows = self.env['product.product'].search([('product_tmpl_id','=',self.product_temp_id.id)])
        for prod in product_rows:            
            exist_row = self.env['product.order.line.variants'].search([('product_order_line_id','=',self.id),('product_id','=',prod.id)], limit=1)
            if not exist_row:
                res = {
                        'product_order_line_id': self.id,
                        'product_id': prod.id,
                        'price_unit': prod.standard_price,
                        'sale_price': prod.list_price,
                        'attr_val': prod.display_name or prod.barcode,                     
                        'prod_qty': 0
                        }
                po_line_obj.create(res)
        
    @api.constrains('price_unit')
    def _check_negative(self):
        for rec in self:
            if rec.price_unit < 0.0 :
                raise exceptions.ValidationError(_('Unit Price should be positive number!'))
        
    @api.depends('product_total_qty', 'price_unit', 'taxes_id')
    def _compute_amount(self):
        for line in self:
            taxes = line.taxes_id.compute_all(line.price_unit, line.order_id.currency_id, line.product_total_qty, product=line.product_temp_id, partner=line.order_id.partner_id)
            line.update({
                'price_tax': taxes['total_included'] - taxes['total_excluded'],
                'price_total': taxes['total_included'],
                'price_subtotal': taxes['total_excluded'],
            })
    
    def write(self, vals):
        res = super(ProductOrderLine, self).write(vals)
        
        product_order_line_variants_value = vals.get('product_order_line_variants', False)
        price_unit= vals.get('price_unit', False)
        date_planned= vals.get('date_planned', False)
        date_planned_prod = datetime.datetime.strptime(str(self.date_planned), '%Y-%m-%d').strftime('%Y-%m-%d %H:%M:%S') 
        
        #---------------        
        po_line_obj = self.env['purchase.order.line']
        taxes_id= self.taxes_id
        tax_ids = []
        if not taxes_id:
            tax_ids = []
        else:
            for tax_line in taxes_id:
                tax_ids.append(tax_line.id)
        
        #-----------------if variant Quantity not change and unit price change----------------
        if price_unit or date_planned or tax_ids and not product_order_line_variants_value:
            for variant_line in self.product_order_line_variants:
                if variant_line.prod_qty > 0:
                    po_line_id = po_line_obj.search([('order_id','=',self.order_id.id),('product_id','=',variant_line.product_id.id),('is_bonus_product','=',False)], limit=1)
                    po_line_res = {
                                #'price_unit': variant_line.price_unit or self.price_unit,
                                'date_planned':date_planned_prod,
                                'taxes_id': [(6, 0, tax_ids)],
                            }
                    po_line_id.write(po_line_res)
        
        #-----------------if variant Quantity change----------------
        if product_order_line_variants_value:
            updated_str=""
            updated_total_qty = 0
            for line1 in self.product_order_line_variants:
#                 if line1.prod_qty > 0:
                addflag=False
                delflag=False
                line1_id = line1.id
                line1_var = line1.attr_val
                line1_qty = int(line1.prod_qty)
                line1_price_unit = line1.price_unit
                
                #--------------------------Start for size Quantity generate-----------
                if updated_str=="" and line1_qty:
                    updated_str =str(line1_var)+':'+str(line1_qty)
                elif line1_qty > 0:
                    updated_str +=', '+str(line1_var)+':'+str(line1_qty)
                
                updated_total_qty += line1_qty
                
                #--------------------------end for variant Quantity generate-----------
                # for line2 in product_order_line_variants_value: 
                #     line2_id=line2[1]
                #     line2_qty_dict=line2[2]
                #     if line1_id==line2_id:
                #         if line2_qty_dict:
                #             line1_qty=int(line2_qty_dict['prod_qty'])
                #             updated_total_qty += int(line2_qty_dict['prod_qty'])
                #             if line1_qty < 0 :
                #                 raise exceptions.ValidationError(_('Product Quantity should be positive number!'))
                #             if line1_qty > 0:
                #                 addflag=True
                #             if line1_qty <= 0:
                #                 delflag=True
                #             break
                #         else:
                #             updated_total_qty += line1_qty
                #         break

                #---------------Purchase order line update or create------------------
                po_line_id = po_line_obj.search([('order_id','=',self.order_id.id),('product_id','=',line1.product_id.id),('is_bonus_product','=',False)], limit=1)
                if po_line_id:
                    if line1_qty <= 0:
                        po_line_id.unlink()
                    else:
                        po_line_res = {
                                'product_qty':line1_qty,
                                'taxes_id': [(6, 0, tax_ids)],
                            }
                        po_line_id.write(po_line_res)     
                else:
                    if line1_qty > 0:
                        create_res_PO = {
                                'order_id':self.order_id.id,
                                'product_id':line1.product_id.id,
                                'date_planned':date_planned_prod,
                                'price_unit': line1.price_unit or self.price_unit,
                                'product_qty':line1_qty,
                                'product_uom':self.product_uom.id,
                                'name':self.name,
                                'taxes_id': [(6, 0, tax_ids)],                            
                            }
                        po_line_obj.create(create_res_PO)   
                        
                #---------------Purchase order line create------------------ 
                #if po_line_id and delflag:
                    #po_line_id.unlink()
                    
            #---------------Article order line update------------------            
            vals ={
                'product_variant_qty':updated_str,
                'product_total_qty':updated_total_qty,
                'taxes_id': [(6, 0, tax_ids)],
                }
        else:
            vals ={}
            
        return super(ProductOrderLine, self).write(vals)
    
    def unlink(self):
        for rec in self:
            product_ids = self.env['product.product'].search([('product_tmpl_id', '=', rec.product_temp_id.id)])
            if product_ids:
                for product in product_ids:
                    record = self.env['purchase.order.line'].search([('order_id', '=', rec.order_id.id), ('product_id', '=', product.id)], limit=1)
                    if record:
                        record.unlink()
        return super(ProductOrderLine, self).unlink()
