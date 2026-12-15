from odoo import models, fields


class CompanyPolicy(models.Model):
    _inherit = 'res.company'

    company_info = fields.Html(string="Company Policy", help="User company policy")


class PolicyWizard(models.TransientModel):
    _name = 'res.company.policy'
    _description = 'res.company.policy'

    company_id = fields.Many2one('res.company', help="Company")
    policy_info = fields.Html(related='company_id.company_info')
