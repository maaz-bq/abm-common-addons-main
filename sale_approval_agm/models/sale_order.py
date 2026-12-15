from odoo import _
from odoo import models
from odoo.exceptions import AccessError, UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_agm_approve(self):
        for order in self:
            if order.state != 'rsm_approved':
                raise UserError(_(
                    'Only sale orders approved by the RSM can be approved by the Manager.'
                ))
            has_support = order._user_has_approval_support()
            if (
                not self.env.user.has_group('sale_approval_core.group_sale_agm')
                and not has_support
            ):
                raise AccessError(_(
                    'You do not have the Sales / AGM (Manager) security group.'
                ))
            if not has_support and not order._is_assigned_agm_user():
                raise AccessError(_(
                    'Only the AGM assigned to this order\'s sales cluster can approve.'
                ))
        self.write({'state': 'agm_approved'})
        return True

    def action_approve(self):
        """Audit approval: only from agm_approved (sale_multilevel_approval)."""
        invalid = self.filtered(lambda o: o.state != 'agm_approved')
        if invalid:
            raise UserError(_(
                'Audit can only approve sale orders that have been approved by the Manager.'
            ))
        return super(SaleOrder, self).action_approve()
