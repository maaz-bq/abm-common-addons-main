from odoo import api, fields, models
from odoo.exceptions import AccessError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    state = fields.Selection(selection_add=[
        ('rsm_approved', 'Approved by RSM'),
        ('agm_approved', 'Approved by Manager'),
    ])

    rsm_user_id = fields.Many2one(
        'res.users',
        string='RSM User',
        related='sale_region_id.rsm_employee_id.user_id',
        store=True,
        readonly=True,
    )
    agm_user_id = fields.Many2one(
        'res.users',
        string='AGM User',
        related='sale_cluster_id.agm_employee_id.user_id',
        store=True,
        readonly=True,
    )

    can_rsm_approve = fields.Boolean(
        compute='_compute_approval_permissions',
        string='Current User Can RSM Approve',
    )
    can_agm_approve = fields.Boolean(
        compute='_compute_approval_permissions',
        string='Current User Can AGM Approve',
    )
    current_user_can_edit = fields.Boolean(
        compute='_compute_approval_permissions',
        string='Current User Can Edit Order',
    )

    _APPROVAL_SUPPORT_EDIT_STATES = (
        'draft', 'rsm_approved', 'agm_approved', 'approve1',
    )

    @api.depends('state', 'rsm_user_id', 'agm_user_id')
    @api.depends_context('uid')
    def _compute_approval_permissions(self):
        user = self.env.user
        has_rsm_group = user.has_group('sale_approval_core.group_sale_rsm')
        has_agm_group = user.has_group('sale_approval_core.group_sale_agm')
        has_support = user.has_group(
            'sale_approval_core.group_sale_approval_support'
        )
        for order in self:
            order.can_rsm_approve = (
                order.state == 'draft'
                and (
                    has_support
                    or (
                        has_rsm_group
                        and order._is_assigned_rsm_user(user)
                    )
                )
            )
            order.can_agm_approve = (
                order.state == 'rsm_approved'
                and (
                    has_support
                    or (
                        has_agm_group
                        and order._is_assigned_agm_user(user)
                    )
                )
            )
            order.current_user_can_edit = order._user_can_edit_order(user)

    def _user_has_approval_support(self, user=None):
        user = user or self.env.user
        return user.has_group('sale_approval_core.group_sale_approval_support')

    def _is_assigned_rsm_user(self, user=None):
        self.ensure_one()
        user = user or self.env.user
        return bool(self.rsm_user_id and self.rsm_user_id == user)

    def _is_assigned_agm_user(self, user=None):
        self.ensure_one()
        user = user or self.env.user
        return bool(self.agm_user_id and self.agm_user_id == user)

    def _user_can_edit_order(self, user=None):
        """Whether user may edit header/lines for this order in its current state."""
        self.ensure_one()
        user = user or self.env.user
        state = self.state

        if self._user_has_approval_support(user):
            return state in self._APPROVAL_SUPPORT_EDIT_STATES

        if state == 'draft':
            return user.has_group('sales_security.group_create_so')

        if state == 'rsm_approved':
            return (
                user.has_group('sale_approval_core.group_sale_rsm')
                and self._is_assigned_rsm_user(user)
            ) or (
                user.has_group('sale_approval_core.group_sale_agm')
                and self._is_assigned_agm_user(user)
            )

        if state == 'agm_approved':
            return (
                user.has_group('sale_approval_core.group_sale_agm')
                and self._is_assigned_agm_user(user)
            )

        if state == 'approve1':
            return user.has_group(
                'sales_security.group_sale_order_accounting_clearance'
            )

        return False

    _APPROVAL_PIPELINE_STATES = ('rsm_approved', 'agm_approved', 'approve1')

    def write(self, vals):
        if self.env.su:
            return super(SaleOrder, self).write(vals)
        for order in self:
            if order.state in self._APPROVAL_PIPELINE_STATES and not order._user_can_edit_order():
                raise AccessError(
                    'You do not have permission to edit this sale order in its '
                    'current approval state.'
                )
            if (
                self.env.user.has_group('sales_security.group_create_so')
                and order.state != 'draft'
                and not order._user_can_edit_order()
            ):
                raise AccessError(
                    'Sales officers cannot edit sale orders after they have '
                    'been submitted for approval.'
                )
        return super(SaleOrder, self).write(vals)
