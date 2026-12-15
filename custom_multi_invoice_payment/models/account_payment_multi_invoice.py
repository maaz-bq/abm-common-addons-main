from odoo import models, fields, api, _
from odoo.addons.helper import validator
from datetime import date
from odoo.exceptions import UserError, ValidationError


class AccountPaymentInvoiceLine(models.Model):
    _name = "account.payment.invoice.line"
    _description = "Multi Invoice Payment"
    _rec_name = 'move_id'

    payment_id = fields.Many2one('account.payment', required=True, ondelete='cascade')
    partner_id = fields.Many2one(related="payment_id.partner_id")
    move_id = fields.Many2one('account.move', string='Invoice/Bill', required=True, ondelete='cascade')
    amount = fields.Float(string='Amount', default=0)
    total_amount = fields.Float(string='Amount Total', default=0)
    due_amount = fields.Float(string='Due Total', default=0)
    paid_amount = fields.Float(string='Paid Total', default=0)
    credit_account = fields.Many2one('account.account', string="Credit Account",
                                     domain=[('internal_type', '=', 'payable')])
    discount = fields.Float(string='Discount Amount', default=0)
    allow_discount = fields.Boolean(related="payment_id.allow_discount", string='Allow Discount')
    invoice_create_date = fields.Datetime(related="move_id.create_date", string='Invoice/Bill Create Date')

    # @api.onchange('discount','amount')
    # def onchange_discount(self):
    #     if self.discount + self.amount > self.due_amount:
    #         raise ValidationError(_('Sum of Discount amount and Amount cannot be greater than due amount'))

    # @api.onchange('move_id')
    # def on_change_amount(self):
    #     self.amount = self.move_id.amount_total
    #     self.paid_amount = self.move_id.payment_amount
    #     self.due_amount = self.move_id.amount_residual_signed
