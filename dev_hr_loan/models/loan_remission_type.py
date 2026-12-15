from odoo import models, fields


class EmployeeLoanRemissionType(models.Model):
    _name = 'loan.remission.type'
    _description = 'loan.remission.type'

    name = fields.Char('Name', required="1")
    debit_account_id = fields.Many2one('account.account', string='Debit Account',
                                                   required="1")
    credit_account_id = fields.Many2one('account.account', string='Credit Account')

