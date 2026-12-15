from odoo import api, models
from odoo.exceptions import AccessError


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    _APPROVAL_PIPELINE_STATES = ('rsm_approved', 'agm_approved', 'approve1')

    def _check_order_line_edit_access(self, orders):
        if self.env.su:
            return
        for order in orders:
            if order.state in self._APPROVAL_PIPELINE_STATES and not order._user_can_edit_order():
                raise AccessError(
                    'You do not have permission to edit sale order lines in the '
                    'current approval state.'
                )
            if (
                self.env.user.has_group('sales_security.group_create_so')
                and order.state != 'draft'
                and not order._user_can_edit_order()
            ):
                raise AccessError(
                    'Sales officers cannot edit sale order lines after the '
                    'quotation has been submitted for approval.'
                )

    @api.model
    def create(self, vals):
        order_id = vals.get('order_id')
        if order_id:
            order = self.env['sale.order'].browse(order_id)
            if order.exists():
                self._check_order_line_edit_access(order)
        return super(SaleOrderLine, self).create(vals)

    def write(self, vals):
        orders = self.mapped('order_id')
        if orders:
            self._check_order_line_edit_access(orders)
        return super(SaleOrderLine, self).write(vals)

    def unlink(self):
        orders = self.mapped('order_id')
        if orders:
            self._check_order_line_edit_access(orders)
        return super(SaleOrderLine, self).unlink()
