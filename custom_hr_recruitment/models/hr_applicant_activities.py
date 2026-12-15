# coding=utf-8
from odoo import fields, models, api, exceptions, _
from datetime import datetime
from odoo.addons.helper import validator
# from odoo.exceptions import UserError


class HrApplicantActivities (models.Model):
	_name = 'hr.applicant.activities'
	_description = 'hr.applicant.activities'

	applicant_id = fields.Many2one('hr.applicant', string='Applicant', required=True, ondelete="cascade")

	activity_name = fields.Char(string="Nature of Activity", size=200, help="Name & Nature of Activity")
	award = fields.Char(string="Honors / Awards / Prize (if any)", size=100)