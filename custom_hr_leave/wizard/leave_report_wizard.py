from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime
import copy
from itertools import groupby


try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class LeaveReportWizard(models.TransientModel):
    _name = "leave.report.wizard"
    _description = "Leave Report Wizard"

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

    file_data = fields.Binary('Leave Report Wizard')
    year = fields.Selection(get_years, string='Year', default=str(datetime.today().year))
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location', default=lambda self: self._get_work_loc(), domain=lambda self: self._set_domain_work_loc())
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

    # @api.constrains('year', 'start_date', 'end_date')
    # def date_constrains(self):
    #     start_date_year = datetime.strptime(str(self.start_date), '%Y-%m-%d').strftime('%Y')
    #     end_date_year = datetime.strptime(str(self.end_date), '%Y-%m-%d').strftime('%Y')
    #     if self.end_date < self.start_date:
    #         raise ValidationError(_('Start date cannot be greater than the end date.'))

    #     if start_date_year == end_date_year:
    #         if start_date_year != self.year:
    #             raise ValidationError(_('Validity from date and to date must be of the year %s.') % self.year)
    #     else:
    #         raise ValidationError(_('Validity from date and to date must be of the same year.'))

    def leave_report_pdf(self):
        year = self.year
        start_date = self.start_date
        end_date = self.end_date
        company_id = self.company_id
        work_location_id = self.work_location_id
        department_id = self.department_id
        employee_id = self.employee_id

        # get data from sql
        data = self.leave_report_sql(year, start_date, end_date, work_location_id, department_id, employee_id)

        return self.env.ref(
            'custom_hr_leave.leave_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def leave_report_excel(self):
        year = self.year
        start_date = self.start_date
        end_date = self.end_date
        company_id = self.company_id
        work_location_id = self.work_location_id
        department_id = self.department_id
        employee_id = self.employee_id

        # get data from sql
        data = self.leave_report_sql(year, start_date, end_date, work_location_id, department_id, employee_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Leave Report (%s - %s).xlsx" % (start_date, end_date)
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
                sheet = workbook.add_worksheet(line[line2][0]['loc_name'])

                sheet.merge_range(4, 0, 5, 0, 'Sl. No.', format1)
                sheet.merge_range(4, 1, 5, 1, 'Employee Name', format1)
                sheet.merge_range(4, 2, 5, 2, 'Employee ID', format1)
                sheet.merge_range(4, 3, 5, 3, 'Work/Job Location', format1)
                sheet.merge_range(4, 4, 5, 4, 'Department', format2)
                sheet.merge_range(4, 5, 5, 5, 'Designation', format2)

                leave_type_list = data['leave_type_list']
                head_col = 6

                for l in range(len(leave_type_list)):
                    sheet.merge_range(4, head_col, 4, head_col+2, leave_type_list[l]['leave_name'], format2)

                    head_col = head_col + 3

                sheet.merge_range(4, head_col, 4, head_col+2, 'Total', format2)
                sheet.merge_range(0, 0, 0, head_col+2, "{0}".format(data['form']['company_id'][1]), format0)
                sheet.merge_range(1, 0, 2, head_col+2,
                                  "Leave Report (%s - %s)" % (start_date, end_date),
                                  format0)
                sheet.merge_range(3, 0, 3, int((head_col+2)/2), 'Work/Job Location: {0}'.format(line[line2][0]['loc_name']), format1)
                sheet.merge_range(3, int((head_col+2)/2) + 1, 3, head_col+2, 'Department Name: {0}'.format(data['dept_name']), format3)

                head_col2 = 6

                for i in range(len(leave_type_list) + 1):
                    sheet.write(5, head_col2, 'Allocation', format2)
                    sheet.write(5, head_col2+1, 'Enjoy', format2)
                    sheet.write(5, head_col2+2, 'Remain', format2)

                    head_col2 = head_col2 + 3

                row = 6
                col = 0
                type_col = 6

                sl_no = 1
                total_alloc_count = 0
                total_leave_count = 0
                total_remain = 0

                for line3 in line[line2]:
                    sheet.write(row, col, sl_no, format5)
                    sheet.write(row, col + 1, line3['emp_name'], format4)
                    sheet.write(row, col + 2, line3['old_emp_id'], format4)
                    sheet.write(row, col + 3, line3['loc_name'], format4)
                    sheet.write(row, col + 4, line3['dept_name'], format4)
                    sheet.write(row, col + 5, line3['job_name'], format4)

                    for j in line3['leave_types']:

                        sheet.write(row, type_col, j['alloc_count'], format5)
                        total_alloc_count = total_alloc_count + j['alloc_count']
                        sheet.write(row, type_col + 1, j['leave_count'], format5)
                        total_leave_count = total_leave_count + j['leave_count']
                        sheet.write(row, type_col + 2, j['leave_remain'], format5)
                        total_remain = total_remain + j['leave_remain']

                        type_col = type_col + 3

                    sheet.write(row, type_col, total_alloc_count, format5)
                    sheet.write(row, type_col + 1, total_leave_count, format5)
                    sheet.write(row, type_col + 2, total_remain, format5)

                    row = row + 1
                    sl_no = sl_no + 1
                    type_col = 6

                    total_alloc_count = 0
                    total_leave_count = 0
                    total_remain = 0

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Leave Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=leave.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def leave_report_sql(self, year, start_date, end_date, work_location_id, department_id, employee_id):
        y = int(year)

        work_loc_filter = ""
        dept_filter = ""
        emp_filter = ""
        work_location_name = "All"
        dept_name = "All"
        filter = ""

        if work_location_id:
            work_loc_filter = "AND emp_tbl.work_location_id = %s" % work_location_id.id
            work_location_name = work_location_id.display_name

        if department_id:
            dept_filter = "AND hd.id = %s" % department_id.id
            dept_name = department_id.display_name

        if employee_id:
            emp_filter = "AND emp_tbl.emp_id = %s" % employee_id.id

        if any([work_location_id, department_id, employee_id]):
            filter = "WHERE" + work_loc_filter + dept_filter + emp_filter
            filter = filter.replace('AND', '', 1)

        leave_type_obj = self.env['hr.leave.type'].search([('year', '=', str(y))], order="sequence ASC")

        leave_type_list = []

        # leave types list
        for rec in leave_type_obj:
            leave_name = rec.display_name
            leave_seq = str(rec.sequence)
            alloc_count = 0
            leave_count = 0
            leave_remain = 0
            vals = {
                'leave_seq': leave_seq,
                'leave_name': leave_name,
                'alloc_count': alloc_count,
                'leave_count': leave_count,
                'leave_remain': leave_remain
            }
            leave_type_list.append(vals)

        # master sql - employee info
        data_sql = """
                    SELECT emp_tbl.emp_id AS emp_id, stl.name AS loc_name, COALESCE(emp_tbl.work_location_id, 100000) AS work_location_id , emp_tbl.old_emp_id AS old_emp_id, emp_tbl.em_name AS emp_name, hd.name AS dept_name, hj.name AS job_name
                    FROM (
                        SELECT hre.id AS emp_id, hre.work_location_id AS work_location_id, hre.name AS emp_name, hre.id_card_no AS old_emp_id, 
                            hre.name AS em_name, hre.department_id AS dept_id, hre.job_id AS job_id
                        FROM hr_employee hre
                        JOIN (SELECT DISTINCT(employee_id) AS employee_id FROM hr_leave_allocation
                        WHERE state='validate') alo ON hre.id = alo.employee_id
                    ) emp_tbl
                    LEFT JOIN hr_department AS hd on hd.id = emp_tbl.dept_id
                    LEFT JOIN hr_job hj ON hj.id = emp_tbl.job_id
                    LEFT JOIN stock_location stl ON stl.id = emp_tbl.work_location_id
                    {0}
                    ORDER BY emp_tbl.old_emp_id, emp_tbl.emp_id
                    """.format(filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        # leave info sql - allocate, leave
        leave_sql = """
                    SELECT tbl1.emp_id, tbl1.sequence, COALESCE(tbl1.alloc_count, 0) AS alloc_count, COALESCE(tbl2.leave_count, 0) AS leave_count
                    FROM(
                        SELECT hlt.sequence AS sequence, hla.employee_id AS emp_id, hla.number_of_days AS alloc_count
                        FROM hr_leave_type hlt
                        LEFT JOIN hr_leave_allocation hla ON hla.holiday_status_id = hlt.id
                        WHERE hla.state='validate' AND hlt.active='True' AND hlt.year = '{0}'
                        GROUP BY hlt.id, hlt.sequence, hla.id, hla.number_of_days
                        ORDER BY hlt.sequence
                        ) tbl1
                    LEFT JOIN (
                        SELECT leave_tbl.sequence, leave_tbl.emp_id, COALESCE(SUM(hld.leave_no), 0) AS leave_count
                        FROM (
                                SELECT hl.id AS leave_id, hlt.sequence AS sequence, hl.employee_id AS emp_id
                                FROM hr_leave hl
                                LEFT JOIN hr_leave_type hlt ON hlt.id = hl.holiday_status_id
                                WHERE hl.state='validate'
                                AND DATE(hl.request_date_to) BETWEEN '{1}' AND '{2}'
                                GROUP BY hl.id, hlt.sequence, hl.employee_id
                            ) leave_tbl
                        LEFT JOIN hr_leave_details hld ON hld.leave_id = leave_tbl.leave_id
                        WHERE DATE(hld.leave_date) BETWEEN '{1}' AND '{2}'
                        GROUP BY leave_tbl.sequence, leave_tbl.emp_id
                        ORDER BY leave_tbl.sequence
                        ) tbl2 ON (tbl2.emp_id = tbl1.emp_id AND tbl2.sequence = tbl1.sequence)
                    ORDER BY tbl1.emp_id, tbl1.sequence
                    """.format(y, start_date, end_date)
        self.env.cr.execute(leave_sql)
        leave_res = self.env.cr.dictfetchall()
        #--------------------
        data_list = []

        # master data - master sql data and leave type list merge
        for rec in data_res:
            vals = {
                'emp_id': rec['emp_id'],
                'emp_name': rec['emp_name'],
                'old_emp_id': rec['old_emp_id'],
                'loc_name': rec['loc_name'],
                'work_location_id': rec['work_location_id'],
                'dept_name': rec['dept_name'],
                'job_name': rec['job_name'],
                'leave_types': copy.deepcopy(leave_type_list)
            }
            data_list.append(vals)

        # updating leave info
        for rec in data_list:       # master data loop
            emp_id = rec['emp_id']
            leave_types_list = rec['leave_types']
            for rec2 in leave_res:      # leave data loop
                leave_emp_id = rec2['emp_id']
                leave_seq = str(rec2['sequence'])
                leave_alloc_count = rec2['alloc_count']
                leave_leave_count = rec2['leave_count']
                # checking whether leave employee id and master data employee id matches
                if leave_emp_id == emp_id:
                    for j in range(len(leave_types_list)):      # leave type list loop
                        type_dict = leave_types_list[j]
                        # checking whether leave type list sequence and leave sequence from leave sql matches
                        if type_dict['leave_seq'] == leave_seq:
                            # updating leave type list in master data
                            type_dict['alloc_count'] = leave_alloc_count
                            type_dict['leave_count'] = leave_leave_count
                            type_dict['leave_remain'] = leave_alloc_count - leave_leave_count
                            break

        # ------------------Billal
        # main_list = []
        # for rec in data_res:
        #     vals = {
        #         'emp_id': rec['emp_id'],
        #         'emp_name': rec['emp_name'],
        #         'old_emp_id': rec['old_emp_id'],
        #         'department_name': rec['dept_name'],
        #         'des_name': rec['job_name']
        #     }
        #     new_type_list = copy.deepcopy(leave_type_list)
        #     for i in range(len(new_type_list)):
        #         type_dict = new_type_list[i]
        #         vals[type_dict['leave_seq']] = type_dict
        #     main_list.append(vals)
        #
        # # ---Billal
        # for m in range(len(main_list)):
        #     main_dict = main_list[m]
        #     main_emp_id = main_dict['emp_id']
        #
        #     for rec2 in leave_res:
        #         leave_emp_id = rec2['emp_id']
        #         leave_seq = str(rec2['sequence'])
        #         alloc_count = rec2['alloc_count']
        #         leave_count = rec2['leave_count']
        #         if leave_emp_id == main_emp_id:
        #             if main_dict[leave_seq]:
        #                 main_dict[leave_seq]['alloc_count'] = alloc_count
        #                 main_dict[leave_seq]['leave_count'] = leave_count
        #                 main_dict[leave_seq]['leave_remain'] = alloc_count - leave_count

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
            'model': "leave.report.wizard",
            'form': self.read()[0],
            'csr': final_data_list,
            'leave_type_list': leave_type_list,
            'year': year,
            'work_location_name': work_location_name,
            'dept_name': dept_name
        }
        return data