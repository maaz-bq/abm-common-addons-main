from odoo import models, fields


class BusinessTypeSetting(models.Model):
    _name = "business.type"
    _description = "Business Type Setting"

    name = fields.Char(string='Business Type', required='True')
