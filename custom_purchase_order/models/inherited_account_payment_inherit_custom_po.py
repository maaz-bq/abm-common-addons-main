from odoo import models, fields, api,_
from datetime import datetime
from datetime import date


class InheritedAccountMoveDynamicCheque(models.Model):
    _inherit = 'account.payment'

    po_id = fields.Many2one('purchase.order', string='Purchase Order', ondelete='cascade')

    # updating cheque book history table and details table
    # def post(self):
    #     move_id = self.env.context.get('active_id')
    #     print('ddddd',move_id)
    #     res = super(InheritedAccountMoveDynamicCheque, self).post()
    #     if self.receipt_cheque_book_id:
    #         self.receipt_cheque_book_id.is_used = True
    #     if self.cheque_number_details_id:
    #         for rec in self:
    #             # rec.cheque_number_id.honour_date = rec.honour_date
    #             # rec.cheque_number_id.amount = rec.amount
    #             # rec.cheque_number_details_id = rec.cheque_number_id.cheque_number_id.id
    #             rec.cheque_number_id.cheque_number_id.is_bill = True
    #             rec.cheque_number_id.cheque_number_id.is_used = True
    #             rec.cheque_number_id.cheque_number_id.is_payment = False
    #             rec.cheque_number_id.cheque_number_id.partner_id = self.partner_id.id
    #             rec.cheque_number_id.cheque_number_id.amount = rec.amount
    #             rec.cheque_number_id.cheque_number_id.honour_date = rec.honour_date
    #             rec.cheque_number_id.cheque_number_id.issue_date = date.today()
    #
    #     cheque_row = self.env['cheque.book.history'].search([
    #         ('cheque_number_id', '=', self.cheque_number_details_id.id),
    #         ('move_id', '=', move_id)
    #     ])
    #
    #     if self.payment_method_id.code == 'check_printing':
    #         if self.cheque_number_details_id:
    #             if len(cheque_row) < 1 :
    #                 self.env['cheque.book.history'].create({
    #                     'move_id': move_id,
    #                     'cheque_number_id': self.cheque_number_details_id.id,
    #                     'issue_date': date.today(),
    #                     'cheque_date': date.today(),
    #                     'honour_date': self.honour_date,
    #                     'amount': self.amount
    #                 })
    #             else:
    #                 cheque_row.honour_date = self.honour_date
    #                 cheque_row.amount = self.amount
    #
    #     return res


