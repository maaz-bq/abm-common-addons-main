from odoo import models, fields, api


class InheritedAccountMoveInheritCustomSaleAccountIntegration(models.Model):
    _inherit = "account.move"
    _description = "Account Move"

    marketing_team_lead_id = fields.Many2one('res.users', string="Marketing Team Lead", copy=False, related='order_id.marketing_team_lead_id')