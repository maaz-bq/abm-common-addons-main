from odoo import api, exceptions, fields, models


class InheritedResCompanyInheritCustomPO(models.Model):
    _inherit = 'res.company'
    
    is_po_product_line = fields.Boolean('Batch Products In Purchase Order', default=False)
    is_purchase_rate_btn = fields.Boolean( default=False)
