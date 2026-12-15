from odoo import fields, models, api, exceptions, _


class HrApplicantLanguages(models.Model):
	_name = 'hr.applicant.languages'
	_description = 'hr.applicant.languages'

	applicant_id = fields.Many2one('hr.applicant', string='Applicant', required=True)

	language = fields.Char(string="Language", size=50)
	reading_skill = fields.Selection(
		string='Reading',
		selection=[('good', 'Good'),
			('average', 'Average'), ('poor', 'Poor')],
		required=False, )
	writing_skill = fields.Selection(
		string='Writing',
		selection=[('good', 'Good'),
			('average', 'Average'), ('poor', 'Poor')],
		required=False, )
	speaking_skill = fields.Selection(
		string='Speaking',
		selection=[('good', 'Good'),
			('average', 'Average'), ('poor', 'Poor')],
		required=False, )