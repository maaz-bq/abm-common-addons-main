from odoo import models, fields, api
from odoo.addons.helper import validator


class ChequeBookAccounts(models.Model):
    _name = "cheque.book.accounts"
    _description = "Cheque Book Accounts"
    _rec_name = 'account_id'

    # name = fields.Char(string='Name', reuired=True)
    bank_id = fields.Many2one('cheque.book.bank', required=True, ondelete='cascade')
    bank_branch_id = fields.Many2one('cheque.book.bank.branch', required=True, ondelete='cascade', domain="[('bank_id', '=', bank_id)]")
    account_type_id = fields.Many2one('cheque.book.account.type', required=True, ondelete='cascade')
    account_id = fields.Many2one('account.account', string='Chart Of Account', required=True, ondelete='cascade', domain="[('user_type_id.name','=','Bank and Cash')]")
    account_no = fields.Char(string='Account Number')

    @api.constrains('bank_id', 'account_id')
    def _check_unique_constraint_cheque_name(self):
        for rec in self:
            msg = 'Account name "%s"' % rec.account_id.name
            envobj = self.env['cheque.book.accounts']
            conditionlist = [('bank_id', '=', rec.bank_id.id),('account_id', '=', rec.account_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)