# coding=utf-8
from odoo import models, api


class HREmployeeRequisitionPrint(models.AbstractModel):
    """ HR Employee Requisition Print Report """

    _name = 'report.custom_hr_employee_requisition.hr_emp_rec_print'
    _description = 'report.custom_hr_employee_requisition.hr_emp_rec_print'

    # @api.model
    # def _get_report_values(self, docids, data=None):
    #     """ Render report with sql
    #         @:param docids
    #         @:param data
    #      """
    #     report_obj = self.env['report']
    #     report = report_obj._get_report_from_name('custom_hr_employee_requisition.hr_emp_rec_print')
    #     docargs = {
    #         'doc_ids': docids,
    #         'doc_model': report.model,
    #         'docs': data['ids'],
    #         'other': data['other'],
    #     }
    #     return report_obj.render('custom_hr_employee_requisition.hr_emp_rec_print', docargs)

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['hr.employee.requisition'].browse(docids)
        return {
            'doc_ids': docs.ids,
            'doc_model': 'hr.employee.requisition',
            'data': data['ids'],
            'other': data['other'],
            'docs': docs,
        }
