from odoo import fields, models, _


class InheritResPartnerAccountPayment(models.Model):
    _inherit = "res.partner"
    _description = "Inherited Res Partner Inherit Customer Payment"

    receive_customer_payment_sms = fields.Boolean(string='Receive Customer Payment SMS',default=False)