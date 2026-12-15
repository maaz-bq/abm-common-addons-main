from odoo import fields, models


class Picking(models.Model):
    _inherit = 'stock.picking'

    technician_name = fields.Many2one('hr.employee', string='Technician Name', readonly=False)
"""
    payment_type = fields.Char(string='Service Mode')
    service_type = fields.Char(string='Service Type')
    amount_in_words = fields.Char(string='Amount Chargeable (in words)')
    warranty_expiry_date = fields.Date(string='Warranty Expiry Date')
    main_product_ids = fields.One2many('delivery.main.product.line', 'delivery_id', string='Main Product Line', copy=True, auto_join=True)
    delivery_for = fields.Char(string='Delivery For')

    @api.model_create_multi
    def create(self, vals_list):
        res = super(Picking, self).create(vals_list)

        # if service_order then
        # technician_name, payment_type, service_type, main_product_ids
        so_obj = self.env['sale.order'].sudo()
        so = so_obj.search([('name', '=', res.origin)])
        if so.so_for == 'service_order':
            res.technician_name = so.technician_name.id
            res.payment_type = so.payment_type
            res.amount_in_words = self.amount_in_words_convert(res.amount_total)
            res.warranty_expiry_date = so.warranty_expiry_date
            res.invoice_for = so.so_for

            main_product_obj = self.env['invoice.main.product.line'].sudo()

            for product in so.order_line:
                mp_line_vals = {
                    'invoice_id': res.id,
                    'product': product.product_id.id,
                    'quantity': product.product_uom_qty
                }

                main_product_obj.create(mp_line_vals)

        return res 
    
    def amount_in_words_convert(self, amount):

        amount_word = " ".join(num2words(amount).title().split('-'))

        return "Taka "+ amount_word + " Only"


class DeliveryMainProductLine(models.Model):
    _name = "delivery.main.product.line"
    _description = "Invoice Main Product Line"

    delivery_id = fields.Many2one('stock.picking', string='Main Product Ref', ondelete='cascade', index=True, copy=False)
    product = fields.Many2one('product.product', string='Product Name')
    quantity = fields.Integer(string='Quantity')
"""