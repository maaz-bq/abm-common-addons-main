from odoo import models, fields, api, _
from odoo.addons.helper import validator
from datetime import datetime
from odoo.exceptions import UserError


class InheritedAccountMoveDynamicCheque(models.Model):
    _inherit = 'account.move'

    cheque_info_ids = fields.One2many('cheque.book.history', 'move_id', string='Cheque Info')
    cheque_number_details_id = fields.Many2one('cheque.book.account.details', string='Cheque Number',
                                               ondelete='cascade', domain="[('is_used', '=', False)]")

    @api.model
    def create(self, vals):
        res = super(InheritedAccountMoveDynamicCheque, self).create(vals)
        if res != None:
            if res.cheque_number_details_id:
                res.update_cheque_details()
        return res

    def write(self, vals):
        rslt = super(InheritedAccountMoveDynamicCheque, self).write(vals)
        if self.cheque_number_details_id:
            self.update_cheque_details()
        return rslt

    def action_post(self):
        res = super(InheritedAccountMoveDynamicCheque, self).action_post()
        if self.cheque_number_details_id:
            if not self.partner_shipping_id:
                raise UserError(
                    _("Delivery Address is mandatory.")
                )
            self.update_cheque_details()
        return res

    def update_cheque_details(self):
        self.cheque_number_details_id.is_journal = True
        self.cheque_number_details_id.is_used = True
        self.cheque_number_details_id.amount = self.amount_total
        if not self.partner_id.id:
            self.cheque_number_details_id.partner_id = self.partner_shipping_id.id
        else:
            self.cheque_number_details_id.partner_id = self.partner_id.id
        self.cheque_number_details_id.issue_date = datetime.today()
        self.cheque_number_details_id.cheque_date = datetime.today()


class InheritedAccountMoveChequeHistory(models.Model):
    _name = "cheque.book.history"
    _description = "Cheque Book History"
    _rec_name = 'cheque_number_id'

    move_id = fields.Many2one('account.move', required=True, ondelete='cascade')
    cheque_number_id = fields.Many2one('cheque.book.account.details', required=True, ondelete='cascade',
                                       domain="[('is_used', '=', False)]")
    bank_id = fields.Many2one('cheque.book.bank', string="Bank", related="cheque_number_id.bank_id")
    bank_branch_id = fields.Many2one('cheque.book.bank.branch', string="Branch",
                                     related="cheque_number_id.bank_branch_id")
    account_id = fields.Many2one('cheque.book.accounts', string="COA",
                                 related="cheque_number_id.cheque_book_account_id")
    account_no = fields.Char('Account Number', related="account_id.account_no")
    amount = fields.Float(string='Amount', required=True, default=0)
    note = fields.Char(string="Note")
    issue_date = fields.Date(string="Issue Date", readonly=True, default=datetime.today())
    cheque_date = fields.Date(string="Cheque Date")
    honour_date = fields.Date(string="Honour Date", readonly=True, default=datetime.today())

    @api.constrains('move_id', 'cheque_number_id')
    def _check_unique_constraint_cheque_number(self):
        for rec in self:
            msg = 'Cheque Number  "%s"' % rec.cheque_number_id.cheque_number
            envobj = self.env['cheque.book.history']
            conditionlist = [('move_id', '=', rec.move_id.id), ('cheque_number_id', '=', rec.cheque_number_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
