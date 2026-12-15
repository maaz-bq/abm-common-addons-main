from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class InheritedResPartnerInheritCustomSale(models.Model):
    _inherit = 'res.partner'

    journal_items_count = fields.Integer(compute='_compute_journal_items', string='Journal Items Count')
    ledger_count = fields.Integer(compute='_compute_ledger_items', string='Ledger Items Count')
    payment_method = fields.Selection([
        ('cash', 'No'),
        ('credit', 'Yes')], string='Is Credit Check?')
    credit_amount = fields.Integer(string='Credit Amount')
    credit_days = fields.Integer(string='Credit Days')

    @api.onchange('credit_amount', 'payment_method')
    def _get_credit_amount_validation(self):
        if self.payment_method == 'cash':
            self.credit_amount = 0

    @api.constrains('credit_amount')
    def _check_credit_amount(self):
        for rec in self:
            if rec.payment_method == 'credit':
                if rec.credit_amount <= 0:
                    raise ValidationError(_('Credit amount should be greater then 0.'))

    def _compute_journal_items(self):
        journal_items_count_list = self.env['account.move.line'].search([('partner_id', '=', self.id)])
        self.journal_items_count = len(journal_items_count_list)

    def _compute_ledger_items(self):
        ledger_count_list = self.env['account.move.line'].search(
            [('partner_id', '=', self.id), '|', ('account_internal_type', '=', 'payable'),
             ('account_internal_type', '=', 'receivable')])
        self.ledger_count = len(ledger_count_list)
