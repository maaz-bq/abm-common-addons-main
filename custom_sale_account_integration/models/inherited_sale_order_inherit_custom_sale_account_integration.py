from odoo import fields, models, api


class InheritedSaleOrderInheritCustomSale(models.Model):
    _inherit = 'sale.order'

    marketing_team_lead_id = fields.Many2one('res.users', string="Marketing Team Lead", copy=False)
    sales_representative_id = fields.Many2one('res.users', string='Sales Representative')

    @api.onchange('partner_id')
    def _onchange_partner_id_on_marketing_team_lead_id(self):
        if self.partner_id:
            if self.partner_id.marketing_team_lead_id:
                self.marketing_team_lead_id = self.partner_id.marketing_team_lead_id.id
                self.sales_representative_id = self.partner_id.sales_representative_id.id
            else:
                self.marketing_team_lead_id = None
