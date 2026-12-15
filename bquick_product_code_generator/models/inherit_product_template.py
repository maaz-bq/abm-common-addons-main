from odoo import api, fields, models, _


class InheritProductTemplate(models.Model):
    _inherit = 'product.template'

    def action_generate_product_template_code(self):
        for product in self:
            product.product_variant_ids.action_generate_product_code()
