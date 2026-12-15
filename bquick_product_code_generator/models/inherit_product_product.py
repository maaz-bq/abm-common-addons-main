from odoo import api, models, _
from odoo.exceptions import ValidationError


class InheritProductTemplate(models.Model):
    _inherit = 'product.product'

    ### It's a recursive function that contact and
    ### return the parent category code and product category code
    def get_complete_product_category_code(self, product_category):
        if not product_category.code:
            raise ValidationError("Please set Product Category for %s" % product_category.name)
        
        if product_category.parent_id:
            category_code = self.get_complete_product_category_code(product_category.parent_id)
            return category_code + product_category.code
        else:
            return product_category.code

    def generate_product_code(self, category_id=False):
        if not category_id and self.categ_id:
            category_id = self.categ_id.id

        if category_id:
            product_category = self.env['product.category'].search([('id', '=', category_id)])
            category_code = self.get_complete_product_category_code(product_category)
            latest_product = self.env['product.product'].search(
                [('product_code', 'ilike', category_code), 
                 ('product_code', '!=', False),
                 ('categ_id', '=', category_id)
                 ],
                limit=1, order='product_code desc')
            if not latest_product:
                product_code = category_code + '0001'
            else:
                last_digits = int(latest_product.product_code[-4:])
                code = f"{last_digits + 1:04}"
                product_code = category_code + code

            return product_code
        return False

    def action_generate_product_code(self):
        for product in self:
            if not product.product_code or product.product_code == '/':
                product_code = product.generate_product_code(product.categ_id.id or False)
                if product_code:
                    product.write({'product_code': product_code})
                    product.write({'default_code': product_code})

    @api.model
    def create(self, vals):
        if vals.get('categ_id', False):
            product_code = self.generate_product_code(vals['categ_id'])
            vals['product_code'] = product_code
            vals['default_code'] = product_code
            
        return super(InheritProductTemplate, self).create(vals)

    def write(self, vals):
        if vals.get('categ_id', False):
            product_code = self.generate_product_code(vals['categ_id'])
            vals['product_code'] = product_code
            vals['default_code'] = product_code

        return super(InheritProductTemplate, self).write(vals)
