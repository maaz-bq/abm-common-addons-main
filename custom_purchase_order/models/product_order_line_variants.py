from odoo import api, exceptions, fields, models, _
from odoo.addons.helper import validator


class ProductOrderLineVariants(models.Model):
    _name = "product.order.line.variants"
    _description = "product.order.line.variants"

    product_order_line_id = fields.Many2one('product.order.line', string='Product Order Line ', index=True,
                                            required=True, ondelete='cascade')

    product_id = fields.Many2one('product.product', required=True, index=True)
    product_uom_id = fields.Many2one('uom.uom', related='product_id.uom_po_id', string='UoM', required=True)
    attr_val = fields.Char(string="Variants")
    price_unit = fields.Float(digits=(10, 2), string='Cost Price', default=0)
    sale_price = fields.Float(digits=(10, 2), string='Sale Price', default=0)
    prod_qty = fields.Integer(string="Quantity")

    @api.onchange('product_id')
    def onchange_article(self):
        for rec in self:
            if rec.product_id:
                rec.price_unit = rec.product_id.standard_price
                rec.sale_price = rec.product_id.list_price
                attr_name = ",".join([ptav.name for ptav in rec.product_id.product_template_attribute_value_ids])
                if attr_name:
                    attr_val = '(' + attr_name + ')'
                else:
                    attr_val = '(' + rec.product_id.display_name + ')'
                rec.attr_val = attr_val

    @api.onchange("prod_qty")
    def _onchange_product_quantity_value(self):
        length = 8
        if len(str(self.prod_qty)) > length:
            field_name = "Product Quantity"
            prod_qty = self.prod_qty
            self.prod_qty = validator._check_integer(self, prod_qty, length)
            return validator._get_number_length_warning_msg(self, field_name, length)

    @api.constrains('prod_qty')
    def _check_negative(self):
        for rec in self:
            if rec.prod_qty < 0:
                raise exceptions.ValidationError(_('Product Quantity should be positive number!'))

    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):
        for rec in self:
            msg = 'Product "%s"' % rec.product_id.name
            envobj = self.env['product.order.line.variants']
            conditionlist = [('product_order_line_id.id', '=', rec.product_order_line_id.id),
                             ('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
