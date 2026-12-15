from odoo import models, fields, api

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class LoanReportWizard(models.Model):
    _name = 'loan.report.wizard'
    _description = 'loan.report.wizard'

    excel_file_data = fields.Binary('Employee Loan Issue Detail')
    employee_id = fields.Many2one('hr.employee', string='Employee')
    department_id = fields.Many2one('hr.department', string='Department')
    location_id = fields.Many2one('stock.location', string='Location', domain=[('state', '=', 'done'), ('is_work_loc', '=', True)])
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    @api.onchange('work_location_id', 'department_id')
    def _onchange_employees(self):
        domain = []

        if self.work_location_id:
            domain += [('work_location_id', '=', self.work_location_id.id)]

        if self.department_id:
            domain += [('department_id', '=', self.department_id.id)]

        return {'domain': {
            'employee_id': domain,
        }}

    def loan_report_pdf(self):
        employee_id = self.employee_id.id
        department_id = self.department_id.id
        location_id = self.location_id.id

        # get data from sql
        data = self.loan_report_sql(employee_id, department_id, location_id)

        return self.env.ref(
            'dev_hr_loan.loan_report_tmpl').with_context(landscape=False).report_action(self, data=data)

    def loan_report_excel(self):
        employee_id = self.employee_id.id
        department_id = self.department_id.id
        location_id = self.location_id.id
        file_name = "Employee Loan Issue Detail.xlsx"
        file_pointer = BytesIO()

        # get data from sql
        data = self.loan_report_sql(employee_id, department_id, location_id)
        workbook = xlsxwriter.Workbook(file_pointer)

        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('center')
        format1.set_text_wrap()
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format2.set_align('left')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format3.set_align('center')
        format3.set_border()
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('right')
        format4.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format5.set_border()

        sheet = workbook.add_worksheet('Employee Loan Issue Detail')

        sheet.merge_range(0, 0, 1, 7, 'Employee Loan Issue Detail', format0)
        sheet.write(2, 0, 'ID', format1)
        sheet.write(2, 1, 'Name', format1)
        sheet.write(2, 2, 'Loan No.', format1)
        sheet.write(2, 3, 'Loan Dt', format1)
        sheet.write(2, 4, 'Loan Amt', format1)
        sheet.write(2, 5, 'Adj Amt', format1)
        sheet.write(2, 6, 'Due Amt', format1)
        sheet.write(2, 7, 'Schedule Amt', format1)

        total_loan_amt = 0
        total_adj_amt = 0
        total_remain_amt = 0
        total_inst_amt = 0

        row = 3
        col = 0
        for rec in data['csr']:
            sheet.write(row, col, rec['id_no'], format2)
            sheet.write(row, col + 1, rec['emp_name'], format2)
            sheet.write(row, col + 2, rec['loan_no'], format3)
            sheet.write(row, col + 3, rec['loan_date'], format3)
            sheet.write(row, col + 4, rec['loan_amt'], format4)
            total_loan_amt = total_loan_amt + rec['loan_amt']
            sheet.write(row, col + 5, rec['adj_amt'], format4)
            total_adj_amt = total_adj_amt + rec['adj_amt']
            sheet.write(row, col + 6, rec['remain_amt'], format4)
            total_remain_amt = total_remain_amt + rec['remain_amt']
            sheet.write(row, col + 7, rec['inst_amt'], format4)
            total_inst_amt = total_inst_amt + rec['inst_amt']
            row = row + 1

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 3, 'Total', format5)
        sheet.write(final_row, final_col + 4, '{0:,.2f}'.format(total_loan_amt), format5)
        sheet.write(final_row, final_col + 5, '{0:,.2f}'.format(total_adj_amt), format5)
        sheet.write(final_row, final_col + 6, '{0:,.2f}'.format(total_remain_amt), format5)
        sheet.write(final_row, final_col + 7, '{0:,.2f}'.format(total_inst_amt), format5)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'excel_file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Employee Loan Issue Detail',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=loan.report.wizard&field=excel_file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def loan_report_sql(self, employee_id, department_id, location_id):

        employeeFilter = ""
        departmentFilter = ""
        locationFilter = ""

        if employee_id:
            employeeFilter = "AND empl.employee_id = %s" % employee_id
        if department_id:
            departmentFilter = "AND empl.department_id = %s" % department_id
        if location_id:
            locationFilter = "AND hre.work_location_id = %s" % location_id

        data_sql = """
                    SELECT hre.id_card_no AS id_no, hre.name AS emp_name, empl.loan_no AS loan_no, empl.start_date AS loan_date, COALESCE(empl.loan_amount, 0) AS loan_amt, COALESCE(empl.n_paid_amount, 0) AS adj_amt, COALESCE(empl.n_remaing_amount, 0) AS remain_amt, COALESCE(empl.installment_amount, 0) AS inst_amt
                    FROM employee_loan empl
                    JOIN hr_employee hre ON hre.id = empl.employee_id
                    WHERE empl.state = 'done' AND empl.loan_no IS NOT NULL
                    {0} {1} {2}
                    ORDER BY hre.name, empl.loan_no
                    """.format(employeeFilter, departmentFilter, locationFilter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        data = {
            'model': 'loan.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
        }

        return data
