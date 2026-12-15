from odoo import models, fields, api, _, exceptions


class InheritedResPartnerInheritCustomSaleAccountIntegration(models.Model):
    _inherit = 'res.partner'
    _description = 'Res Partner'

    marketing_team_lead_id = fields.Many2one('res.users', string="Marketing Team Lead")
    sales_representative_id = fields.Many2one('res.users', string='Sales Representative')

    @api.onchange('marketing_team_lead_id')
    def get_sales_representative(self):
        for rec in self:
            if rec.marketing_team_lead_id:
                get_team = self.env['crm.team'].search([
                    ('user_id', '=', rec.marketing_team_lead_id.id)], limit=1)

                if get_team:
                    rec.team_id = get_team.id
                    sales_representatives = get_team.member_ids
                    return {'domain': {'sales_representative_id': [('id', 'in', sales_representatives.ids)]}}
                else:
                    return {'domain': {'sales_representative_id': []}}

    @api.onchange('user_id')
    def onchange_bill_person(self):
        for rec in self:
            if rec.user_id:
                get_team = self.env['crm.team'].search([
                    ('user_id', '=', rec.user_id.id)], limit=1)

                if get_team:
                    rec.team_id = get_team.id
                    return
                else:
                    get_members = self.env['crm.team'].search([
                        ('member_ids', '=', rec.user_id.id)], limit=1)
                    if get_members:
                        rec.team_id = get_members.id
                        return
