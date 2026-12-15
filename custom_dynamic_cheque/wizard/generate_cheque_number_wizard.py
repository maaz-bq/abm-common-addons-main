from odoo import models, fields, _
from odoo.exceptions import UserError


class GenerateCheque(models.TransientModel):
    _name = 'generate.cheque.wizard'
    _description = 'Generate Cheque Wizard'

    bank_id = fields.Many2one('cheque.book.bank', string='Bank Name')
    bank_branch_id = fields.Many2one('cheque.book.bank.branch',string='Bank Branch Name', domain="[('bank_id', '=', bank_id)]")
    bank_account_id = fields.Many2one('cheque.book.accounts',string='Account', domain="[('bank_id', '=', bank_id), ('bank_branch_id', '=', bank_branch_id)]")
    account_type_id = fields.Many2one('cheque.book.account.type', related="bank_account_id.account_type_id")
    account_no = fields.Char('Account Number', related="bank_account_id.account_no")
    start_no = fields.Integer(string='Start Number', default=0)
    end_no = fields.Integer(string='End Number', default=0)
    prefix = fields.Char(string='Prefix', reuired=True, size=6)
    length = fields.Integer(string='Length', reuired=True, size=6)

    def generate_cheque_number(self):
        if self.length < 1:
            raise UserError(
                _("Warning! Length can't be 0!.")
            )
        if self.end_no == 0 and self.end_no == 0:
            raise UserError(
                _("Warning! Start And End Number can't be 0.")
            )
        length_sum = self.end_no - self.start_no
        length_count = length_sum + 1
        if length_count < 1:
            raise UserError(
                _("Warning! Start And End Number Result can't be 0 or Negative!.")
            )
        number_of_length = self.length
        prefix = self.prefix.upper()
        for i in range(length_count):
            count = i + self.start_no
            cheque_number = prefix +" "+ str(count).zfill(number_of_length)
            self.env['cheque.book.account.details'].create({
                'cheque_number': cheque_number,
                'bank_id': self.bank_id.id,
                'bank_branch_id': self.bank_branch_id.id,
                'cheque_book_account_id': self.bank_account_id.id,
                'prefix': prefix
            })


