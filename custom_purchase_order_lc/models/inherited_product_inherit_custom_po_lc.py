from odoo import models, fields, api
from odoo.addons.helper import validator


class InheritedProductTemplatePOCost(models.Model):
    _inherit = 'product.template'

    is_cost_particular = fields.Boolean('Cost particular', default=False)
