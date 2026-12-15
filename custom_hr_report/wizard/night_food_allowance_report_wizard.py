from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime
from itertools import groupby

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO

class NightFoodAllowanceReportWizard(models.TransientModel):
    _name = "night.food.allowance.report.wizard"
    _description = "Night Food Allowance Report Wizard"

    file_data = fields.Binary('Night Food Allowance Report Wizard')
    start_date = fields.Date(string='From Date')
    end_date = fields.Date(string='To Date', default=fields.Date.today())
    department_id = fields.Many2one('hr.department', string='Department')
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location', default=lambda self: self._get_work_loc(), domain=lambda self: self._set_domain_work_loc())
    touch_time_after = fields.Selection([
        ('8', '08:00'),
        ('9', '09:00'),
        ('10', '10:00'),
        ('11', '11:00'),
        ('12', '12:00'),
        ('13', '13:00'),
        ('14', '14:00'),
        ('15', '15:00'),
        ('16', '16:00'),
        ('17', '17:00'),
        ('18', '18:00'),
        ('19', '19:00'),
        ('20', '20:00'),
        ('21', '21:00'),
        ('22', '22:00'),
        ('23', '23:00'),
    ], string='Touch Time After', required=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('End date cannot be greater than the start date.'))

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

    def night_food_allowance_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        touch_time_after = self.touch_time_after
        department_id = self.department_id
        work_location_id = self.work_location_id

        # get data from sql
        data = self.night_food_allowance_report_sql(start_date, end_date, touch_time_after, department_id, work_location_id)

        return self.env.ref('custom_hr_report.night_food_allowance_report_id').with_context(landscape=True).report_action(self, data=data)

    def night_food_allowance_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        touch_time_after = self.touch_time_after
        department_id = self.department_id
        work_location_id = self.work_location_id

        # get data from sql
        data = self.night_food_allowance_report_sql(start_date, end_date, touch_time_after, department_id, work_location_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Night Food Allowance Report.xlsx"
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

                sheet.merge_range(0, 0, 0, 4, "{0}".format(data['form']['company_id'][1]), format0)
                sheet.merge_range(1, 0, 2, 4,
                                  "Night Food Allowance Report",
                                  format0)

                sheet.merge_range(3, 0, 3, 1, 'From Date: {0}'.format(start_date), format1)
                sheet.write(3, 2, 'Touch Time After: {0}'.format(data['touch_time_after']), format2)
                sheet.merge_range(3, 3, 3, 4, 'To Date: {0}'.format(end_date), format3)

                sheet.write(4, 0, 'Date', format2)
                sheet.write(4, 1, 'Employee ID', format2)
                sheet.write(4, 2, 'Name of Employee', format1)
                sheet.write(4, 3, 'Punch Time', format1)
                sheet.write(4, 4, 'Department', format1)
                sheet.write(4, 5, 'Designation', format1)



                row = 5
                col = 0

                for line3 in line[line2]:
                    sheet.write(row, col, datetime.strptime(str(line3['date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                    sheet.write(row, col + 1, line3['emp_id_card'], format5)
                    sheet.write(row, col + 2, line3['employee_name'], format4)
                    sheet.write(row, col + 3, line3['timestamp'], format4)
                    sheet.write(row, col + 4, line3['department_name'], format4)
                    sheet.write(row, col + 5, line3['designation_name'], format4)

                    row = row + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Night Food Allowance Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=night.food.allowance.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def night_food_allowance_report_sql(self, start_date, end_date, touch_time_after, department_id, work_location_id):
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
        data_sql = """
                    SELECT DATE(ua.timestamp) AS date, hr.id_card_no AS emp_id_card, hr.name AS employee_name,ua.timestamp as timestamp, hd.name AS department_name, hj.name AS designation_name, COALESCE(hr.work_location_id, 100000) AS work_location_id, sl.name AS location_name
                    FROM user_attendance ua
                    JOIN hr_employee hr ON hr.id = ua.employee_id
                    LEFT JOIN hr_job hj ON hj.id = hr.job_id
                    LEFT JOIN stock_location sl ON sl.id = hr.work_location_id
                    LEFT JOIN hr_department hd ON hd.id = hr.department_id
                    WHERE ua.valid='True' AND (EXTRACT(hour from ua.timestamp) + 6) = {0} AND DATE(ua.timestamp) BETWEEN '{1}' AND '{2}' {3} {4}
                    GROUP BY DATE(ua.timestamp), hr.name, hj.name, hr.id_card_no, hd.name, hr.work_location_id, sl.name, ua.timestamp
                    ORDER BY hr.id_card_no, hr.name, DATE(ua.timestamp)
                    """.format(touch_time_after, start_date, end_date,  dept_filter, work_loc_filter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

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
            'model': "night.food.allowance.report.wizard",
            'form': self.read()[0],
            'csr': final_data_list,
            'touch_time_after': dict(self._fields['touch_time_after'].selection).get(self.touch_time_after),
            'work_loc_name': work_location_name,
            'dept_name': dept_name,
        }
        return data

