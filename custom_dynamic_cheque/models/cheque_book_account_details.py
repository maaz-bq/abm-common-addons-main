from odoo import models, fields, api
from odoo.addons.helper import validator
from datetime import datetime


class ChequeBookAccountDetails(models.Model):
    _name = "cheque.book.account.details"
    _description = "Cheque Book Account Details"
    _order = 'id asc'
    _rec_name = 'cheque_number'

    name = fields.Char(string='Name')
    bank_id = fields.Many2one('cheque.book.bank', required=True, ondelete='cascade')
    bank_branch_id = fields.Many2one('cheque.book.bank.branch', required=True, ondelete='cascade')
    cheque_book_account_id = fields.Many2one('cheque.book.accounts', string="COA", required=True, ondelete='cascade')
    account_no = fields.Char('Account Title', related="cheque_book_account_id.account_no")
    account_type_id = fields.Many2one('cheque.book.account.type', related="cheque_book_account_id.account_type_id")
    partner_id = fields.Many2one('res.partner', 'Issued To',)
    prefix = fields.Char(string='Prefix', reuired=True, size=6)
    cheque_number = fields.Char(string='Cheque Number', reuired=True, size=20)
    is_bill = fields.Boolean(default=False, string="Bill")
    is_journal = fields.Boolean(default=False, string="Journal")
    is_used = fields.Boolean(default=False, string="Used")
    is_payment = fields.Boolean(default=False, string="Payment")
    issue_date = fields.Date(string="Issue Date")
    cheque_date = fields.Date(string="Cheque Date", default=datetime.today())
    honour_date = fields.Date(string="Honour Date")
    amount = fields.Float(string="Amount")

    def js_python_method(self, model_name, active_id):
        pass

    @api.constrains('cheque_number')
    def _check_unique_constraint_cheque_number(self):
        for rec in self:
            msg = 'Cheque Number "%s"' % rec.cheque_number
            envobj = self.env['cheque.book.account.details']
            conditionlist = [('cheque_number', '=', rec.cheque_number)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)