from odoo import _
from odoo import models
from odoo.exceptions import AccessError, UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_rsm_approve(self):
        for order in self:
            if order.state != 'draft':
                raise UserError(_(
                    'Only draft sale orders can be approved by the RSM.'
                ))
            has_support = order._user_has_approval_support()
            if (
                not self.env.user.has_group('sale_approval_core.group_sale_rsm')
                and not has_support
            ):
                raise AccessError(_(
                    'You do not have the Sales / RSM security group.'
                ))
            if not has_support and not order._is_assigned_rsm_user():
                raise AccessError(_(
                    'Only the RSM assigned to this order\'s sales region can approve.'
                ))
        self.write({'state': 'rsm_approved'})
        return True
