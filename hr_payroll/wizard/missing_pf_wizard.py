from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime, timedelta, date
from calendar import monthrange


class MissingPFWizard(models.TransientModel):
    _name = "missing.pf.wizard"
    _description = "Missing PF Wizard"

    year = fields.Selection(
        [(str(yearno), str(yearno)) for yearno in range(2021, ((date.today().year) + 5))],
        default=date.today().year, string='Year', required=True)

    month = fields.Selection([
        ('01', 'January'),
        ('02', 'February'),
        ('03', 'March'),
        ('04', 'April'),
        ('05', 'May'),
        ('06', 'June'),
        ('07', 'July'),
        ('08', 'August'),
        ('09', 'September'),
        ('10', 'October'),
        ('11', 'November'),
        ('12', 'December'),
    ], string='Month', required=True)

    def missing_pf_generate(self):
        m = int(self.month)
        y = int(self.year)
        ndays = monthrange(y, m)[1]
        start_date = date(y, m, 1)
        end_date = date(y, m, ndays)

        slip_obj = self.env['hr.payslip'].sudo().search([('state', '=', 'done'), ('date_from', '>=', start_date), ('date_to', '<=', end_date)])

        for rec in slip_obj:
            pf_line = rec.line_ids.filtered(lambda x: x.code == 'PF')
            pf_amt = (-1) * pf_line.amount

            #pf_deny = rec.employee_id.employee_type_id.is_deny_pf
            #emp_obj = self.env['hr.employee'].sudo().search([('id', '=', rec.employee_id.id), ('active', '=', True), ('employee_type_id.is_deny_pf', '=', False)], limit=1)
            #if pf_deny == False:
            pf_obj = self.env['hr.employee.pf'].sudo().search([('employee_id', '=', rec.employee_id.id), ('year', '=', str(rec.date_from.year)), ('month', '=', str(rec.date_from.month).zfill(2)), ('contribution_type', '=', 'salary')], limit=1)
            if pf_obj:
                if pf_obj.state != 'draft':
                    continue
                else:
                    if pf_amt > 0:
                        cpf_type = self.env.company.cpf_type
                        cpf_percentage = self.env.company.cpf_percentage
                        cpf_amt = 0
                        if cpf_type == 'cpf_pf':
                            cpf_amt = round((pf_amt * cpf_percentage) / 100, 2)
                        elif cpf_type == 'cpf_basic':
                            basic = rec.line_ids.filtered(lambda x: x.code == 'BASIC').amount
                            cpf_amt = round((basic * cpf_percentage) / 100, 2)
                        elif cpf_type == 'cpf_gross':
                            gross_salary = rec.employee_id.contract_id.gross_salary
                            cpf_amt = round((gross_salary * cpf_percentage) / 100, 2)

                        pf_obj.pf_amount = pf_amt
                        pf_obj.cpf_amount = cpf_amt
                    else:
                        pf_obj.sudo().unlink()
            else:
                if pf_amt > 0:
                    cpf_type = self.env.company.cpf_type
                    cpf_percentage = self.env.company.cpf_percentage
                    cpf_amt = 0
                    if cpf_type == 'cpf_pf':
                        cpf_amt = round((pf_amt * cpf_percentage) / 100, 2)
                    elif cpf_type == 'cpf_basic':
                        basic = rec.line_ids.filtered(lambda x: x.code == 'BASIC').amount
                        cpf_amt = round((basic * cpf_percentage) / 100, 2)
                    elif cpf_type == 'cpf_gross':
                        gross_salary = rec.employee_id.contract_id.gross_salary
                        cpf_amt = round((gross_salary * cpf_percentage) / 100, 2)

                    self.env['hr.employee.pf'].sudo().create([{
                        'employee_id': rec.employee_id.id,
                        'year': str(rec.date_from.year),
                        'month': str(rec.date_from.month).zfill(2),
                        'pf_amount': pf_amt,
                        'cpf_amount': cpf_amt,
                        'contribution_type': 'salary'
                    }])

    def cpf_generate(self):
        pf_rows = self.env['hr.employee.pf'].sudo().search([('year', '=', self.year), ('month', '=', self.month), ('contribution_type', '=', 'salary'), ('state', '=', 'draft')])
        cpf_type = self.env.company.cpf_type
        cpf_percentage = self.env.company.cpf_percentage
        for rec in pf_rows:
            cpf_amt = 0
            if cpf_type == 'cpf_pf':
                cpf_amt = round((rec.pf_amount * cpf_percentage) / 100, 2)
            elif cpf_type == 'cpf_basic':
                basic = rec.employee_id.contract_id.wage
                cpf_amt = round((basic * cpf_percentage) / 100, 2)
            elif cpf_type == 'cpf_gross':
                gross_salary = rec.employee_id.contract_id.gross_salary
                cpf_amt = round((gross_salary * cpf_percentage) / 100, 2)

            rec.cpf_amount = cpf_amt
    def action_pf_done(self):
        pf_rows = self.env['hr.employee.pf'].sudo().search([('year', '=', self.year), ('month', '=', self.month), ('state', '=', 'draft')])
        for rec in pf_rows:
            rec.state = 'done'