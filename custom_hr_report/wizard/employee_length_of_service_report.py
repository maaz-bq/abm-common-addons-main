from odoo import fields, models, api
from calendar import monthrange
from datetime import date
import datetime
from datetime import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class EmployeeLengthOfServiceReportWizard(models.TransientModel):
    _name = "employee.length.of.service.report.wizard"
    _description = "Employee Length of Service Report"

    file_data = fields.Binary('Employee Length of Service Report')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location',
                                       default=lambda self: self._get_work_loc(),
                                       domain=lambda self: self._set_domain_work_loc())
    department_id = fields.Many2one('hr.department', string='Department')
    employee_id = fields.Many2one('hr.employee', string='Employee')

    @api.model
    def _set_domain_work_loc(self):
        if self.env.user.work_location_id:
            return [('is_work_loc', '=', True), ('state', '=', 'done'), ('id', '=', self.env.user.work_location_id.id)]
        else:
            return [('is_work_loc', '=', True), ('state', '=', 'done')]

    @api.model
    def _get_work_loc(self):
        if self.env.user.work_location_id:
            return self.env.user.work_location_id.id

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

    def employee_length_of_service_report_excel(self):
        work_location_id = self.work_location_id
        department_id = self.department_id
        employee_id = self.employee_id

        # get data from sql
        data = self.employee_length_of_service_report_sql(work_location_id, department_id, employee_id)


        file_name = "Employee Length of Service Report (%s - %s).xlsx"
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        # main header formatting
        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()

        # column header formatting
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('left')
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('center')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format3.set_align('right')
        format3.set_border()

        # body formatting
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('left')
        format4.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format5.set_align('center')
        format5.set_border()
        format6 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format6.set_align('right')
        format6.set_border()

        # grand total formatting
        format7 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format7.set_border()
        format8 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True})
        format8.set_border()
        format9 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format9.set_border()

        sheet = workbook.add_worksheet('Employee Length of Service Report')

        sheet.merge_range(0, 0, 0, 6, "{0}".format(data['form']['company_id'][1]), format0)

        sheet.merge_range(0, 0, 2, 6,
                          "Employee Length of Service Report",
                          format0)

        sheet.write(4, 0, 'Sl.', format2)
        sheet.write(4, 2, 'Employee ID', format2)
        sheet.write(4, 2, 'Employee Name', format2)
        sheet.write(4, 3, 'Joining Date', format2)
        sheet.write(4, 4, 'Designation', format2)
        sheet.write(4, 5, 'Work/Job Location', format2)
        sheet.write(4, 6, 'Service Period', format2)

        row = 5
        col = 0

        sl_no = 1

        for rec in data['csr']:
            sheet.write(row, col + 0, sl_no, format5)
            sheet.write(row, col + 1, rec['emp_id'], format4)
            sheet.write(row, col + 2, rec['emp_name'], format5)
            sheet.write(row, col + 3, rec['emp_joining_date'], format4)
            sheet.write(row, col + 4, rec['department_name'], format4)
            sheet.write(row, col + 5, rec['work_location_name'], format4)
            sheet.write(row, col + 6, rec['length_of_service'], format4)

            row = row + 1
            sl_no = sl_no + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Employee Length of Service Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=employee.length.of.service.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def employee_length_of_service_report_pdf(self):
        work_location_id = self.work_location_id
        department_id = self.department_id
        employee_id = self.employee_id
        # get data from sql
        data = self.employee_length_of_service_report_sql(work_location_id, department_id, employee_id)
        return self.env.ref('custom_hr_report.employee_length_of_service_report_tmpl').with_context(
            landscape=True).report_action(self, data=data)

    def employee_length_of_service_report_sql(self, work_location_id, department_id, employee_id):
        work_loc_filter = ""
        dept_filter = ""
        emp_filter = ""
        work_location_name = "All"
        dept_name = "All"
        domain = []

        if work_location_id:
            work_loc_filter = "AND he.work_location_id = %s" % work_location_id.id
            work_location_name = work_location_id.display_name

        if department_id:
            domain += [('department_id', '=', department_id.id)]
            dept_filter = "AND hre.department_id = %s" % department_id.id
            dept_name = department_id.display_name

        if employee_id:
            domain += [('id', '=', employee_id.id)]
            emp_filter = "AND hre.id = %s" % employee_id.id

        data_sql = """
                    SELECT tbl1.emp_id, tbl1.emp_name, tbl1.emp_id_card, tbl1.emp_joining_date, tbl1.dept_id, tbl1.des_id, tbl1.work_loc_id, tbl1.work_location_name, tbl1.department_name
                    FROM(
                        SELECT he.id AS emp_id, he.name AS emp_name, he.id_card_no AS emp_id_card, he.initial_employment_date AS emp_joining_date, he.department_id AS dept_id, he.job_id AS des_id,
                        he.work_location_id AS work_loc_id, sl.name as work_location_name, hd.name AS department_name
                        FROM hr_employee he
                        LEFT JOIN hr_contract hc ON hc.employee_id = he.id
                        LEFT JOIN stock_location sl ON he.work_location_id = sl.id
                        LEFT JOIN hr_department hd on hd.id = he.department_id
                        WHERE hc.state = 'open' AND he.active = 'true' {0} {1} {2}
                        GROUP BY he.id, he.name, he.id_card_no, he.initial_employment_date, he.department_id , he.job_id, he.work_location_id , hc.hra,sl.name, hd.name
                        ) tbl1
                    GROUP BY tbl1.emp_id, tbl1.emp_name, tbl1.emp_id_card, tbl1.emp_joining_date, tbl1.dept_id, tbl1.des_id, tbl1.work_loc_id, tbl1.work_location_name, tbl1.department_name
                    ORDER BY tbl1.emp_id_card, tbl1.emp_name
                    """.format(work_loc_filter, dept_filter, emp_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()
        data_list = []

        for d in data_res:
            length_domain = self.env['hr.employee'].search(
                [('id', '=', d['emp_id'])])
            vals = {
                'emp_id': d['emp_id'],
                'emp_name': d['emp_name'],
                'emp_joining_date': d['emp_joining_date'],
                'department_name': d['department_name'],
                'work_location_name': d['work_location_name'],
                'length_of_service': length_domain.length_of_service,
            }
            data_list.append(vals)

        data = {
            'model': "employee.length.of.service.report.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'work_location_name': work_location_name,
            'department_name': dept_name,
        }
        return data
