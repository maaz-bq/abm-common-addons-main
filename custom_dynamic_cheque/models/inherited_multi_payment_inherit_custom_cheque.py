from odoo import models, fields,api
from datetime import date


# class InheritedMultiPaymentDynamicCheque(models.TransientModel):
#     _inherit = 'account.payment.register.line'
#     _description = 'Account Payment Register Line'
#
#     receipt_cheque_book_id = fields.Many2one('receipt.cheque.book', string='Receipt Cheque', ondelete='cascade',
#                                              domain="[('is_used', '=', False)]")
#     cheque_amount = fields.Float(related='receipt_cheque_book_id.amount')
#     register_cheque_number_id = fields.Many2one('cheque.book.account.details', ondelete='cascade',
#                                        domain="[('is_used', '=', False)]")
#     honour_date = fields.Date(string="Honour Date")
#     payment_method_id = fields.Many2one(related='account_payment_register_id.payment_method_id')


class InheritedMultiPaymentRegister(models.TransientModel):
    _inherit = 'account.custom.payment.register'

    is_bill_cheque = fields.Boolean(default=True)
    receipt_cheque_book_id = fields.Many2one('receipt.cheque.book', string='Receipt Cheque', ondelete='cascade',
                                             domain="[('is_used', '=', False)]")
    cheque_amount = fields.Float(string="Cheque Amount", related='receipt_cheque_book_id.amount')
    register_cheque_number_id = fields.Many2one('cheque.book.account.details', ondelete='cascade',
                                                domain="[('is_used', '=', False)]")
    honour_date = fields.Date(string="Honour Date")

    def create_payments(self):
        res = super(InheritedMultiPaymentRegister, self).create_payments()
        payment_info = self.env['account.payment'].search(res['domain'])
        for data in self:
            if data.receipt_cheque_book_id:
                data.receipt_cheque_book_id.is_used = True
                for rec in self.register_line_ids:
                    self.env['receipt.cheque.book.line'].create({
                        'move_id': rec.move_id.id,
                        'head_id': data.receipt_cheque_book_id.id,
                        'amount': rec.move_id.amount_total,
                        'due_amount': rec.move_id.amount_residual_signed,
                        'paid_amount': rec.move_id.payment_amount,
                    })
                for rec in payment_info:
                    payment = self.env['account.payment'].browse(rec.id)
                    payment.receipt_cheque_book_id = data.receipt_cheque_book_id.id

            if data.register_cheque_number_id:
                data.register_cheque_number_id.is_bill = True
                data.register_cheque_number_id.is_used = True
                data.register_cheque_number_id.is_payment = False
                data.register_cheque_number_id.partner_id = data.partner_id.id
                data.register_cheque_number_id.amount = data.total_invoice_amount
                data.register_cheque_number_id.honour_date = data.honour_date
                data.register_cheque_number_id.issue_date = date.today()
                for rec in self.register_line_ids:
                    self.env['cheque.book.history'].create({
                            'move_id': rec.move_id.id,
                            'cheque_number_id': data.register_cheque_number_id.id,
                            'issue_date': date.today(),
                            'cheque_date': date.today(),
                            'honour_date': data.honour_date,
                            'amount': rec.amount_payment
                        })
                for rec in payment_info:
                        payment = self.env['account.payment'].browse(rec.id)
                        payment.cheque_number_details_id = data.register_cheque_number_id.id
                        payment.honour_date = data.honour_date
        return res

    @api.onchange('payment_method_id')
    def _onchange_payment_method_id(self):
        for record in self:
            if self.payment_method_id.code == 'check_printing':
                record.is_bill_cheque = True
            else:
                record.is_bill_cheque = False