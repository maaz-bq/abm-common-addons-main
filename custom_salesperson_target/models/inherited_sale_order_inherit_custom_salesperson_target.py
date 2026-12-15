from odoo import models


class InheritedSaleOrderInheritCustomSalespersonTarget(models.Model):
    _inherit = "sale.order"

    def action_confirm(self):
        res = super(InheritedSaleOrderInheritCustomSalespersonTarget, self).action_confirm()
        for order in self:
            salestarget_id = self.env['salesperson.target'].search([
                ('crm_team_id', '=', order.team_id.id),
                ('year', '=', (order.date_order).strftime('%Y')),
                ('month', '=', (order.date_order).strftime('%m')),
                ('state', 'in', ['open'])], order="id", limit=1)
            salesman_target_line_id = self.env['salesperson.target.line'].search([
                ('salesman_target_parent_id', '=', salestarget_id.id),
                ('crm_team_id', '=', order.team_id.id),
                ('salesperson_id', '=', order.user_id.id)], order="id", limit=1)
            if salestarget_id and salesman_target_line_id:
                for target_line in salesman_target_line_id:
                    if order.user_id == target_line.salesperson_id:
                        achieve_amt = target_line.achieve_amt + order.amount_untaxed
                        target_line.write({'achieve_amt': achieve_amt})
        return res
