from odoo import fields, models, api, _
from calendar import monthrange
from datetime import datetime
from datetime import date
from itertools import groupby

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class OneTimePunchSummaryReportWizard(models.TransientModel):
    _name = "one.time.punch.summary.report.wizard"
    _description = "One Time Punch Summary Report Wizard"

    def get_years(self):
        """ Get company start year and display_year from res_company """
        year_list = []
        company = self.env.company
        if company.start_date:
            # start_year = int(str(company.start_date).split("-")[0])
            start_year = company.start_date.year
            if company.display_year:
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
        else:
            if company.display_year:
                start_year = datetime.today().year
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
            else:
                list_format = '%s' % datetime.today().year, datetime.today().year
                year_list.append(list_format)
        return year_list

    file_data = fields.Binary('One Time Punch Summary Report Wizard')
    year = fields.Selection(get_years, string='Year', default=str(datetime.today().year))
    department_id = fields.Many2one('hr.department', string='Department')
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location', default=lambda self: self._get_work_loc(), domain=lambda self: self._set_domain_work_loc())
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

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

    def one_time_punch_summary_report_excel(self):
        year = self.year
        month = self.month
        department_id = self.department_id
        work_location_id = self.work_location_id

        # get data from sql
        data = self.one_time_punch_summary_report_sql(month, year, department_id, work_location_id)

        file_name = "One Time Punch Summary Report (%s - %s).xlsx" % (data['month'], data['year'])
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

        for line in data['csr']:
            for line2 in line:
                sheet = workbook.add_worksheet(line[line2][0]['location_name'])

                sheet.merge_range(0, 0, 0, 5, "{0}".format(data['form']['company_id'][1]), format0)
                sheet.merge_range(1, 0, 2, 5,
                                  "One Time Punch Summary Report (%s - %s)" % (data['month'], data['year']),
                                  format0)

                sheet.merge_range(3, 0, 3, 2, 'Work/Job Location: {0}'.format(line[line2][0]['location_name']), format1)
                sheet.merge_range(3, 3, 3, 5, 'Department Name: {0}'.format(data['dept_name']), format3)

                sheet.write(4, 0, 'Employee ID No', format1)
                sheet.write(4, 1, 'Employee Name', format1)
                sheet.write(4, 2, 'Department', format1)
                sheet.write(4, 3, 'Designation', format1)
                sheet.write(4, 4, 'One Time Punch Days', format2)
                sheet.write(4, 5, 'Total Days', format2)

                row = 5
                col = 0

                for line3 in line[line2]:
                    sheet.write(row, col, line3['emp_id_card'], format4)
                    sheet.write(row, col + 1, line3['employee_name'], format4)
                    sheet.write(row, col + 2, line3['department_name'], format4)
                    sheet.write(row, col + 3, line3['designation_name'], format4)
                    sheet.write(row, col + 4, line3['punch_days'], format5)
                    sheet.write(row, col + 5, line3['one_time_punch'], format5)

                    row = row + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'One Time Punch Summary Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=one.time.punch.summary.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def one_time_punch_summary_report_pdf(self):
        year = self.year
        month = self.month
        department_id = self.department_id
        work_location_id = self.work_location_id

        # get data from sql
        data = self.one_time_punch_summary_report_sql(month, year, department_id, work_location_id)

        return self.env.ref(
            'custom_hr_report.one_time_punch_summary_report_tmpl').with_context(landscape=True).report_action(self,
                                                                                                              data=data)

    def one_time_punch_summary_report_sql(self, month, year, department_id, work_location_id):
        m = int(month)
        y = int(year)
        ndays = monthrange(y, m)[1]
        start_date = date(y, m, 1)
        end_date = date(y, m, ndays)

        dept_filter = ""
        work_loc_filter = ""
        dept_name = "All"
        work_location_name = "All"

        if department_id:
            dept_filter = "AND hr.department_id = %s" % department_id.id
            dept_name = department_id.display_name

        if work_location_id:
            work_loc_filter = "AND hr.work_location_id = %s" % work_location_id.id
            work_location_name = work_location_id.display_name
        
        #ha.worked_hours < 1
        data_sql = """
                    SELECT hr.name AS employee_name, hj.name AS designation_name, hr.id_card_no AS emp_id_card, COALESCE(hr.work_location_id, 100000) AS work_location_id,
                    hd.name AS department_name, COUNT(ha.worked_hours) AS one_time_punch, sl.name AS location_name,
                    array_to_string(array_agg(CASE WHEN ha.punch_count = 1 THEN EXTRACT(DAY FROM ha.attendance_date)  ELSE NULL END), ', ')  AS punch_days 
                    FROM hr_attendance ha
                    JOIN hr_employee hr ON hr.id = ha.employee_id
                    LEFT JOIN hr_job hj ON hj.id = hr.job_id
                    LEFT JOIN stock_location sl ON sl.id = hr.work_location_id
                    LEFT JOIN hr_department hd ON hd.id = hr.department_id
                    WHERE ha.punch_count = 1 AND DATE(ha.attendance_date) BETWEEN '{0}' and '{1}' {2} {3}
                    GROUP BY hr.name, hj.name, hr.id_card_no, hd.name, hr.work_location_id, sl.name
                    ORDER BY hr.id_card_no, hr.name
                    """.format(start_date, end_date, dept_filter, work_loc_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()
        data_list = []

        for d in data_res:
            punch_days = ''
            if d['punch_days']:
                punch_days = ', '.join(map(str, sorted(list(map(int, d['punch_days'].split(', '))))))
            vals = {
                'employee_name': d['employee_name'],
                'designation_name': d['designation_name'],
                'emp_id_card': d['emp_id_card'],
                'work_location_id': d['work_location_id'],
                'location_name': d['location_name'],
                'department_name': d['department_name'],
                'punch_days': punch_days,
                'one_time_punch': d['one_time_punch'],
            }
            data_list.append(vals)

        # define a fuction for key
        def key_func(k):
            return k['work_location_id']

        data_list = sorted(data_list, key=key_func)

        final_data_list = []

        for key, value in groupby(data_list, key_func):
            vals = {
                key: list(value)
            }
            final_data_list.append(vals)

        data = {
            'model': "one.time.punch.summary.report.wizard",
            'form': self.read()[0],
            'csr': final_data_list,
            'month': dict(self._fields['month'].selection).get(self.month),
            'year': year,
            'work_loc_name': work_location_name,
            'dept_name': dept_name,
        }
        return data
