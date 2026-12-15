from datetime import datetime, timedelta

from odoo import models, fields, _, api
from odoo.exceptions import AccessError, ValidationError


# cash requisition parent table
class CashRequisitions(models.Model):
    _name = "cash.requisition"
    _description = "Cash Requisition Information"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "name desc"

    name = fields.Char(string='Requisition Name', required=True, copy=False, readonly=True,
                       states={'draft': [('readonly', False)]}, index=True, default=lambda self: _('New'))

    journal_id = fields.Many2one('account.journal', string='Journal', readonly=True,
                                 states={'draft': [('readonly', False)]}, domain="[('company_id', '=', company_id)]")

    user_id = fields.Many2one(related='invoice_user_id', string='User')
    company_id = fields.Many2one(comodel_name='res.company', string='Company',
                                 store=True, readonly=True,
                                 compute='_compute_company_id')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        ('issued', 'Issued'),
        ('cancel', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, index=True, tracking=True, default='draft')
    created_date = fields.Datetime(string='Created Date', required=True, readonly=True, index=True,
                                   states={'draft': [('readonly', False)]}, copy=False, default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string='Created By', index=True, tracking=True,
                              default=lambda self: self.env.user)
    debit_acc_id = fields.Many2one('account.account', string="Debit Account")
    credit_acc_id = fields.Many2one('account.account', string="Credit Account")
    project_name = fields.Char(string="Project Name")
    work_station = fields.Char(string="Work Station")
    designation = fields.Char(string="Designation")
    cash_requisition_line_ids = fields.One2many('cash.requisition.line', 'cash_requisition_id',
                                                string='Cash Requisition Line', copy=True,
                                                states={'cancel': [('readonly', True)],
                                                        'confirm': [('readonly', True)]})

    @api.onchange('designation')
    def _default_designation(self):
        employee = self.env['hr.employee'].sudo().search([("user_id", "=", self.user_id.id)], limit=1)
        if employee.job_title:
            self.designation = employee.job_title
        elif employee.job_id:
            self.designation = employee.job_id
        else:
            self.designation = ''

    @api.depends('journal_id')
    def _compute_company_id(self):
        for move in self:
            move.company_id = move.journal_id.company_id or move.company_id or self.env.company

    @api.constrains('debit_acc_id', 'credit_acc_id')
    def _check_duplicate_account(self):
        if self.debit_acc_id.id != False & self.credit_acc_id.id != False:
            if self.debit_acc_id == self.credit_acc_id:
                raise AccessError(
                    _("Warning! Debit & Credit Account shouldn't be same.")
                )

    # state changing actions
    def action_confirm(self):
        for rec in self:
            if len(rec.cash_requisition_line_ids) <= 0:
                raise AccessError(
                    _("Warning! You have to add at least one cash requisition line.")
                )
            else:
                rec.state = 'confirm'
                rec.name = self.env['ir.sequence'].get('cash_requisition_code')

    def action_approve(self):
        self.state = 'approve'

    def action_issued(self):
        for rec in self:
            if len(rec.debit_acc_id) <= 0:
                raise AccessError(
                    _("Warning! Debit Account is missing.")
                )
            elif len(rec.credit_acc_id) <= 0:
                raise AccessError(
                    _("Warning! Credit Account is missing.")
                )
            else:
                for line in rec.cash_requisition_line_ids:
                    if line.issued_amount <= 0:
                        raise AccessError(
                            _("Warning! Issued Amount is missing.")
                        )
                    else:
                        rec.state = 'issued'

                cash_req_lines = self.env['cash.requisition.line'].search([('cash_requisition_id', '=', rec.id)])
                if len(cash_req_lines) > 0:
                    move_line = []
                    journal_id = self.env['account.journal'].search([('code', '=', 'JRV')], limit=1)

                    if not journal_id:
                        journal_id = self.env['account.journal'].search([('type', '=', 'general')], limit=1)
                        
                    total_debit_amt = 0
                    for l in cash_req_lines:
                        debit_id = l.debit_acc_id
                        credit_id = rec.credit_acc_id
                        debit_val = {
                            'account_id': debit_id.id,
                            'debit': l.issued_amount,
                            'name': rec.name,
                            'exclude_from_invoice_tab': False,
                        }
                        move_line.append((0, 0, debit_val))
                        total_debit_amt = total_debit_amt + l.issued_amount

                    credit_val = {
                        'account_id': credit_id.id,
                        'credit': total_debit_amt,
                        'name': rec.name,
                        'exclude_from_invoice_tab': False,
                    }
                    move_line.append((0, 0, credit_val))
                    self.env['account.move'].create({
                        'ref': rec.name,
                        'name': '/',
                        'journal_id': journal_id.id,
                        'line_ids': move_line,
                    })

    def action_cancel(self):
        self.state = 'cancel'

    def action_draft(self):
        orders = self.filtered(lambda s: s.state in ['cancel', 'confirm', 'approve', 'issued', 'cancel'])
        return orders.write({
            'state': 'draft',
        })


# cash requisition child table
class CashRequisitionProductLine(models.Model):
    _name = "cash.requisition.line"
    _description = "Cash Requisition Line Information"

    cash_requisition_id = fields.Many2one('cash.requisition', ondelete='cascade', required=True)
    company_id = fields.Many2one(related='cash_requisition_id.company_id', store=True, readonly=True)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string='Company Currency', readonly=True,
                                          store=True, help='Utility field to express amount currency')
    sequence = fields.Integer(index=True, help="Gives the sequence no.", default=1)
    purpose = fields.Char(string='Purpose', required=True)
    particular_qty = fields.Char(string='Quantity')
    demand_amount = fields.Monetary(string='Demand Amount', store=True,
                                    currency_field='company_currency_id', required=True)
    demand_date = fields.Datetime(string='Demand Date', help='Demand Date', required=True,
                                  default=lambda self: datetime.now() + timedelta(days=1))
    debit_acc_id = fields.Many2one('account.account', string="Debit Account", readonly=False)
    user_id = fields.Many2one('res.users', string='Demand User', index=True, tracking=True,
                              default=lambda self: self.env.user, required=True)
    remarks = fields.Text(string='Remarks')
    issued_amount = fields.Monetary(string='Issued Amount', store=True, currency_field='company_currency_id')
    issued_remarks = fields.Char(string='Issuer Remarks')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        ('merge', 'Merged'),
        ('issued', 'Issued'),
        ('cancel', 'Cancelled'),
    ], related='cash_requisition_id.state', string='Cash Requisition Status', readonly=True, copy=False, store=True,
        default='draft')

    @api.onchange('cash_requisition_id.debit_acc_id')
    def _default_debit_acc(self):
        if self.cash_requisition_id.debit_acc_id:
            self.debit_acc_id = self.cash_requisition_id.debit_acc_id
        else:
            self.debit_acc_id = False

    @api.constrains('demand_date', 'cash_requisition_id.created_date')
    def _constrains_date_check(self):
        for rec in self:
            if rec.demand_date < rec.cash_requisition_id.created_date:
                raise ValidationError(_('Demand date cannot be lesser than the created date.'))


class CashRequisitionPrintReport(models.AbstractModel):
    _name = 'report.requisition_management.cash_requisition_report_id'
    _description = 'Cash Requisition Report'

    @api.model
    def get_report_values(self, docids, data=None):
        docargs = {
            'doc_ids': docids,
            'doc_model': 'cash.requisition',
            'docs': self.env['cash.requisition'].browse(docids),
        }
        return docargs
