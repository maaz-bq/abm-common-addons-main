# coding=utf-8
from odoo import fields, models, api, exceptions, _
from datetime import datetime
from odoo.addons.helper import validator
# from odoo.exceptions import UserError

class HrApplicantAcademic(models.Model):
	_name = 'hr.applicant.academic'
	_description = 'hr.applicant.academic'

	applicant_id = fields.Many2one('hr.applicant', string='Applicant', required=True, ondelete="cascade")

	exam_name = fields.Char('Exam Name', size=150)
	expire = fields.Boolean('Expire', help="Expire", default=False)
	start_date = fields.Date('Study years (FROM)')
	end_date = fields.Date('Study years (TO)')
	passing_year = fields.Char(string="Passing year", size=20, null=True)
	exam_held_year = fields.Char('Exam Held (Year)')
	institute_id = fields.Char(string='Name of School / College / University', size=200, help="School, University, Company, Certification Authority")
	result = fields.Char(String="Result", size=20)
	study_field = fields.Char('Subject / Group', translate=True)
	board_id = fields.Char(string='University / Board with Country', size=200, help="University / Board with Country")
	scholarship_info = fields.Char(string="Scholarship / Distinction")

