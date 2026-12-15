from odoo import fields, models, _, api
from odoo.exceptions import ValidationError
import math
import datetime


class EmployeeLoanEarlySettlementRemissionWizard(models.TransientModel):
    _name = "emp.loan.early.settle.remission.wizard"
    _description = "Employee Loan Early Settlement Remission Wizard"

    employee_id = fields.Many2one('hr.employee', string='Employee')
    type = fields.Selection([
        ('es', 'Early Settlement'),
        ('remission', 'Remission')
    ], string='Type', default='es')
    loan_amt = fields.Float('Loan Amount')
    paid_amt = fields.Float('Paid Amount')
    remain_amt = fields.Float('Remaining Amount')
    new_remain_amt = fields.Float('New Remaining Amount', compute='_compute_new_remain_amt')
    term = fields.Integer('Term')
    amount = fields.Float()
    remission_reason = fields.Many2one('loan.remission.type', 'Remission Reason')
    remain_term = fields.Float('Remaining Term')
    journal_id = fields.Many2one('account.journal', 'Journal')
    debit_account_id = fields.Many2one('account.account', 'Debit Account')
    credit_account_id = fields.Many2one('account.account', 'Credit Account')

    @api.model
    def default_get(self, fields):
        res = super(EmployeeLoanEarlySettlementRemissionWizard, self).default_get(fields)
        active_id = self.env.context.get('active_id')
        loan_obj = self.env['employee.loan'].browse(active_id)
        res['employee_id'] = loan_obj.employee_id.id
        res['loan_amt'] = loan_obj.loan_amount
        res['paid_amt'] = loan_obj.paid_amount
        res['remain_amt'] = loan_obj.remaing_amount
        res['term'] = loan_obj.term
        res['journal_id'] = loan_obj.loan_type_id.journal_id.id if loan_obj.loan_type_id.journal_id else None
        res['debit_account_id'] = loan_obj.loan_type_id.loan_account.id if loan_obj.loan_type_id.loan_account else None
        unpaid_inst_lines = loan_obj.installment_lines.filtered(lambda x: x.is_paid is False)
        res['remain_term'] = len(unpaid_inst_lines)
        return res
        
    @api.onchange('remission_reason')
    def _onchange_remission_reason(self):
        if self.remission_reason:
            self.debit_account_id = self.remission_reason.debit_account_id.id

    @api.onchange('amount', 'type')
    def _onchange_early_settle_amt_check(self):
        if self.amount > self.remain_amt:
            if self.type == 'es':
                raise ValidationError("Early Settlement Amount can't be more than remain amount.")
            else:
                raise ValidationError("Remission Amount can't be more than remain amount.")

    @api.depends('amount')
    def _compute_new_remain_amt(self):
        if self.amount <= self.remain_amt:
            self.new_remain_amt = self.remain_amt - self.amount

    def recompute_inst_and_confirm(self):
        new_distribution = False

        type = self.type

        active_id = self.env.context.get('active_id')
        loan_obj = self.env['employee.loan'].browse(active_id)

        unpaid_inst_lines = loan_obj.installment_lines.filtered(lambda x: x.is_paid is False)
        new_remain_amt = self.new_remain_amt
        pay_amt = self.amount

        ref = ''

        if len(unpaid_inst_lines) > 0:
            # account move create start --------
            vals = {
                'date': datetime.date.today(),
                'journal_id': self.journal_id and self.journal_id.id,
                'company_id': self.env.user.company_id.id,
                'partner_id': loan_obj.partner_id.id
            }
            acc_move_id = self.env['account.move'].create(vals)
            # account move create end --------

        # early settlement or remission loop
        for rec in range(len(unpaid_inst_lines)):
            inst_amt = unpaid_inst_lines[rec].installment_amt

            if inst_amt <= pay_amt:
                pay_amt = pay_amt - inst_amt
                unpaid_inst_lines[rec].is_paid = True
                unpaid_inst_lines[rec].move_id = acc_move_id.id or None

                # early settlement or remission
                if type == 'es':
                    unpaid_inst_lines[rec].is_early_settlement = True
                else:
                    unpaid_inst_lines[rec].is_remission = True

                # Account Move Reference
                ref = ref + unpaid_inst_lines[rec].name + ', '

                if pay_amt == 0:
                    break
            else:
                unpaid_inst_lines[rec - 1].installment_amt = unpaid_inst_lines[rec - 1].installment_amt + pay_amt
                new_distribution = True
                pay_amt = 0
                break

        # journal entry start ----------------

        if type == 'es':
            ref = 'Early Settlement: ' + ref  # Early Settlement Move Reference
        else:
            ref = 'Remission: ' + ref  # Remission Move Reference

        lst = []

        lst.append((0, 0, {
            'account_id': self.debit_account_id.id or False,
            'partner_id': loan_obj.partner_id.id or False,
            'name': ref,
            'debit': self.amount or 0.0,
        }))

        lst.append((0, 0, {
            'account_id': self.credit_account_id.id or False,
            'partner_id': loan_obj.partner_id.id or False,
            'name': ref,
            'credit': self.amount or 0.0,
        }))

        acc_move_id.line_ids = lst
        acc_move_id.ref = ref
        # journal entry end ----------------
        
        # recomputing installment lines
        if new_distribution:
            unpaid_inst_lines = loan_obj.installment_lines.filtered(lambda x: x.is_paid is False)
            last_remain_amt = new_remain_amt
            new_term = len(unpaid_inst_lines)
            new_inst = math.ceil(last_remain_amt / new_term)

            for rec2 in range(len(unpaid_inst_lines)):
                if last_remain_amt < new_inst:
                    new_inst = last_remain_amt

                unpaid_inst_lines[rec2].installment_amt = new_inst
                last_remain_amt = last_remain_amt - new_inst

                if last_remain_amt < 0:
                    break
