from odoo import models, fields

class ResCompany(models.Model):
    _inherit = 'res.company'
    
    token = fields.Text(string="Whatsapp Access Token")
    phone_number_id = fields.Text(string="Phone Number ID")