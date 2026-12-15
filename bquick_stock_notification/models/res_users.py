from odoo import models, fields

class ResUsers(models.Model):
    _inherit = 'res.users'

    whatsapp_number = fields.Char('Whatsapp Number')