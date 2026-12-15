from odoo import fields, models


class SalesCenter(models.Model):
    _name = "sales.center"
    _description = "Installation Address"

    name = fields.Char(string='Name')
    street = fields.Char(string='Street')
    area = fields.Char(string='area')
    district = fields.Char(string='district')
    division = fields.Char(string='division')
    gdl_zone = fields.Char(string='GDL Zone')
