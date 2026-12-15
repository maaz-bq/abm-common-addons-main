from odoo import models, fields, api,_
from datetime import datetime
from datetime import date


class InheritedAccountMoveDynamicCheque(models.Model):
    _inherit = 'account.payment'

    cheque_number_id = fields.Many2one('cheque.book.history',  ondelete='cascade', domain="[('move_id.name', '=', communication),('cheque_number_id.is_used', '=', False)]")
    cheque_number_details_id = fields.Many2one('cheque.book.account.details', string='Cheque Number',  ondelete='cascade', domain="[('is_used', '=', False)]")
    receipt_cheque_book_id = fields.Many2one('receipt.cheque.book', string='Receipt Cheque',  ondelete='cascade', domain="[('is_used', '=', False),('partner_id', '=', partner_id)]")
    honour_date = fields.Date(string="Honour Date")

    @api.onchange('cheque_number_id')
    def on_change_cheque_id(self):
        if self.cheque_number_id and self.cheque_number_id.amount != 0:
            self.amount = self.cheque_number_id.amount

    # updating cheque book history table and details table
    def post(self):
        move_id = self.env.context.get('active_id')
        res = super(InheritedAccountMoveDynamicCheque, self).post()
        if self.receipt_cheque_book_id:
            self.receipt_cheque_book_id.is_used = True
        if self.cheque_number_details_id:
            for rec in self:
                # rec.cheque_number_id.honour_date = rec.honour_date
                # rec.cheque_number_id.amount = rec.amount
                # rec.cheque_number_details_id = rec.cheque_number_id.cheque_number_id.id
                rec.cheque_number_id.cheque_number_id.is_bill = True
                rec.cheque_number_id.cheque_number_id.is_used = True
                rec.cheque_number_id.cheque_number_id.is_payment = False
                rec.cheque_number_id.cheque_number_id.partner_id = self.partner_id.id
                rec.cheque_number_id.cheque_number_id.amount = rec.amount
                rec.cheque_number_id.cheque_number_id.honour_date = rec.honour_date
                rec.cheque_number_id.cheque_number_id.issue_date = date.today()

        # if from -- bill register payment
        if move_id:
            cheque_row = self.env['cheque.book.history'].search([
                ('cheque_number_id', '=', self.cheque_number_details_id.id),
                ('move_id', '=', move_id)
            ])

            if self.payment_method_id.code == 'check_printing':
                if self.cheque_number_details_id:
                    if len(cheque_row) < 1 :
                        self.env['cheque.book.history'].create({
                            'move_id': move_id,
                            'cheque_number_id': self.cheque_number_details_id.id,
                            'issue_date': date.today(),
                            'cheque_date': date.today(),
                            'honour_date': self.honour_date,
                            'amount': self.amount
                        })
                    else:
                        cheque_row.honour_date = self.honour_date
                        cheque_row.amount = self.amount

        return res

    @api.model
    def create(self, vals):
        res = super(InheritedAccountMoveDynamicCheque, self).create(vals)
        if res != None:
            if res.cheque_number_details_id:
                res.update_cheque_details()
            if self.receipt_cheque_book_id:
                self.receipt_cheque_book_id.is_used = True
        return res

    def write(self, vals):
        rslt = super(InheritedAccountMoveDynamicCheque, self).write(vals)
        if self.cheque_number_details_id:
            self.update_cheque_details()
        if self.receipt_cheque_book_id:
            self.receipt_cheque_book_id.is_used = True
        return rslt

    def update_cheque_details(self):
        self.cheque_number_details_id.is_used = True
        self.cheque_number_details_id.is_payment = True
        self.cheque_number_details_id.partner_id = self.partner_id.id
        self.cheque_number_details_id.amount = self.amount
        self.cheque_number_details_id.honour_date = self.honour_date
        self.cheque_number_details_id.issue_date = datetime.today()
        self.cheque_number_details_id.cheque_date = datetime.today()
