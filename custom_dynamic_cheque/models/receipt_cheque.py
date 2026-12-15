from odoo import models, fields, api,_
from odoo.addons.helper import validator
from odoo.exceptions import UserError
from datetime import datetime


class ReceiptChequeBook(models.Model):
    _name = "receipt.cheque.book"
    _description = "Receipt Cheque Book"
    _order = 'id asc'
    _rec_name = 'cheque_no'

    bank_id = fields.Many2one('cheque.book.bank', required=True, ondelete='cascade')
    bank_branch_id = fields.Many2one('cheque.book.bank.branch', required=True, ondelete='cascade', domain="[('bank_id', '=', bank_id)]")
    cheque_book_account_id = fields.Many2one('cheque.book.accounts', string="COA", ondelete='cascade', domain="[('bank_id', '=', bank_id), ('bank_branch_id', '=', bank_branch_id)]")
    account_no = fields.Char('Account Title', size=30)
    cheque_no = fields.Char('Cheque Number', size=40, copy=False)
    account_type_id = fields.Many2one('cheque.book.account.type', related="cheque_book_account_id.account_type_id")
    partner_id = fields.Many2one('res.partner', 'Customer',domain="[('customer_rank','>', 0)]")
    is_used = fields.Boolean(default=False, string="Used")
    issue_date = fields.Date(string="Issue Date")
    cheque_date = fields.Date(string="Cheque Date", default=datetime.today())
    honour_date = fields.Date(string="Honour Date")
    amount = fields.Float(string="Amount")
    receipt_cheque_line_ids = fields.One2many('receipt.cheque.book.line', 'head_id', string='Cheque Line')

    def write(self, vals):
        rslt = super(ReceiptChequeBook, self).write(vals)
        if self.amount < 1:
            raise UserError(
                _("Warning! Amount can't be 0 or less then 0.")
            )
        return rslt

    @api.constrains('bank_id','partner_id','cheque_no','receipt_cheque_line_ids')
    def _check_unique_constraint_bank_cheque_no(self):
        for rec in self:
            if rec.amount < 1:
                raise UserError(
                    _("Warning! Amount can't be 0 or less then 0.")
                )
            # if len(rec.receipt_cheque_line_ids) < 1:
            #     raise UserError(
            #         _("Warning! Add Atleast One Invoice Line.")
            #     )
            msg = 'Cheque "%s"' % rec.cheque_no
            envobj = self.env['receipt.cheque.book']
            conditionlist = [('bank_id', '=', rec.bank_id.id),('partner_id', '=', rec.partner_id.id),('cheque_no', '=', rec.cheque_no)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)


class ReceiptChequeBookLine(models.Model):
    _name = "receipt.cheque.book.line"
    _description = "Cheque Book Line With Invoice"

    head_id = fields.Many2one('receipt.cheque.book', required=True, ondelete='cascade')
    partner_id = fields.Many2one(related="head_id.partner_id")
    move_id = fields.Many2one('account.move', string='Invoice', required=True, ondelete='cascade',
                              domain="[('invoice_payment_state', '=', 'not_paid'),('partner_id', '=', partner_id),('type', '!=', 'in_invoice'),('state', '=', 'posted')]")
    amount = fields.Float(string='Amount Total', default=0)
    due_amount = fields.Float(string='Due Total', default=0)
    paid_amount = fields.Float(string='Paid Total', default=0)

    @api.onchange('move_id')
    def on_change_amount(self):
        self.amount = self.move_id.amount_total
        self.paid_amount = self.move_id.payment_amount
        self.due_amount = self.move_id.amount_residual_signed

    @api.constrains('move_id','head_id')
    def _check_unique_constraint_cheque(self):
        for rec in self:
            msg = 'Invoice  "%s"' % rec.move_id.name
            envobj = self.env['receipt.cheque.book.line']
            conditionlist = [('head_id', '=', rec.head_id.id), ('move_id', '=', rec.move_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)