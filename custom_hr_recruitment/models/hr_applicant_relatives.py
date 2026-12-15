# coding=utf-8
from odoo import fields, models, api, exceptions, _


class HrApplicantRelatives(models.Model):
	_name = 'hr.applicant.relatives'
	_description = 'hr.applicant.relatives'

	applicant_id = fields.Many2one('hr.applicant', string='Applicant', required=True)

	name = fields.Char(string="Name", size=100)
	designation = fields.Char(string="Designation", size=50)
	department = fields.Char(string="Department & Workstation", size=50)
	organization = fields.Char(string="Organization", size=100)
	relation = fields.Char(string="Relationship", size=50)


class HrApplicantRelativesOutside(models.Model):
	_name = 'hr.applicant.relatives.outside'
	_description = 'hr.applicant.relatives.outside'

	applicant_id = fields.Many2one('hr.applicant', string='Applicant', required=True)

	name = fields.Char(string="Name", size=100)
	designation_department = fields.Char(string="Designation & Department", size=150)
	organization = fields.Char(string="Organization", size=100)
	org_contact = fields.Text(string="Contact address & Phone number", size=100)
	relation = fields.Char(string="Relationship", size=50)