# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.tools.float_utils import float_compare


class AccountMove(models.Model):
    _inherit = 'account.move'

    sj_is_salary_journal = fields.Boolean(
        compute='_compute_sj_salary_journal_totals',
        string='Salary journal (HRMS)',
    )
    sj_line_count = fields.Integer(
        compute='_compute_sj_salary_journal_totals',
        string='Salary journal line count',
    )
    sj_line_debit_total = fields.Monetary(
        compute='_compute_sj_salary_journal_totals',
        currency_field='company_currency_id',
        string='Salary journal debit total',
    )
    sj_line_credit_total = fields.Monetary(
        compute='_compute_sj_salary_journal_totals',
        currency_field='company_currency_id',
        string='Salary journal credit total',
    )
    sj_voucher_balanced = fields.Boolean(
        compute='_compute_sj_salary_journal_totals',
        string='Salary journal balanced',
    )
    sj_line_totals_need_banner = fields.Boolean(
        compute='_compute_sj_salary_journal_totals',
        string='Show salary journal totals banner',
    )

    @api.depends('ref', 'line_ids.debit', 'line_ids.credit')
    def _compute_sj_salary_journal_totals(self):
        tokens = ('|run:', '|slip:', '|adhoc')
        for move in self:
            ref = move.ref or ''
            is_salary = any(token in ref for token in tokens)
            move.sj_is_salary_journal = is_salary
            if not is_salary:
                move.sj_line_count = 0
                move.sj_line_debit_total = 0.0
                move.sj_line_credit_total = 0.0
                move.sj_voucher_balanced = True
                move.sj_line_totals_need_banner = False
                continue
            lines = move.line_ids
            move.sj_line_count = len(lines)
            debit = sum(lines.mapped('debit'))
            credit = sum(lines.mapped('credit'))
            move.sj_line_debit_total = debit
            move.sj_line_credit_total = credit
            currency = move.company_currency_id
            precision = currency.rounding if currency else 0.01
            move.sj_voucher_balanced = (
                float_compare(debit, credit, precision_rounding=precision) == 0
            )
            # Odoo 13 loads journal lines in pages (~40); tree footers sum visible rows only.
            move.sj_line_totals_need_banner = move.sj_line_count > 40