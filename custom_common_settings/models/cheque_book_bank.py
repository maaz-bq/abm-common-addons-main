from odoo import models, fields, api
from odoo.addons.helper import validator


class ChequeBookBank(models.Model):
    _name = "cheque.book.bank"
    _description = "Cheque Book Bank"

    name = fields.Char(string='Name', reuired=True)
    swift_code = fields.Char(string='Swift Code')
    routing = fields.Char(string='Routing')
    remarks = fields.Text(string='Remarks')
    active = fields.Boolean(default=True)

    debit_acc = fields.Many2one('account.account', 'Debit A/C', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)
    credit_acc = fields.Many2one('account.account', 'Credit A/C', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)
    excise_dr = fields.Many2one('account.account', 'Excise A/C', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)
    interest_income_cr = fields.Many2one('account.account', 'Interest Income A/C', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)
    tax_dr = fields.Many2one('account.account', 'TAX A/C', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)
    other_charge_acc = fields.Many2one('account.account', 'Other Charge A/C', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)

    # not used
    profit_dr = fields.Many2one('account.account', 'Profit (Dr.)', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)
    profit_cr = fields.Many2one('account.account', 'Profit (Cr.)', domain="[('user_type_id.type', '!=', 'view')]", tracking=True)

    journal_id = fields.Many2one('account.journal', string='Journal', tracking=True)

    @api.constrains('name')
    def _check_unique_constraint_cheque_name(self):
        for rec in self:
            msg = 'Bank name "%s"' % rec.name
            envobj = self.env['cheque.book.bank']
            conditionlist = [('name', '=', rec.name)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

