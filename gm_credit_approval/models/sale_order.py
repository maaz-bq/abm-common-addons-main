from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    credit_approval_state = fields.Selection([
        ('not_requested', 'Not Requested'),
        ('waiting', 'Waiting for GM'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='Credit Approval', default='not_requested', tracking=True, copy=False)
    credit_request_user_id = fields.Many2one(
        'res.users', string='Credit Requested By', readonly=True, copy=False,
    )
    credit_request_date = fields.Datetime(
        string='Credit Request Date', readonly=True, copy=False,
    )
    credit_approver_id = fields.Many2one(
        'res.users', string='Credit Approved/Rejected By', readonly=True, copy=False,
    )
    credit_approval_date = fields.Datetime(
        string='Credit Approval Date', readonly=True, copy=False,
    )
    can_request_credit_approval = fields.Boolean(
        compute='_compute_credit_approval_permissions',
        string='Current User Can Request Credit Approval',
    )
    can_credit_approve = fields.Boolean(
        compute='_compute_credit_approval_permissions',
        string='Current User Can Credit Approve',
    )
    can_credit_reject = fields.Boolean(
        compute='_compute_credit_approval_permissions',
        string='Current User Can Credit Reject',
    )
    credit_check_blocked = fields.Boolean(
        compute='_compute_credit_check_blocked',
        string='Credit Check Blocked',
    )

    _CREDIT_REQUESTABLE_STATES = ('not_requested', 'rejected')
    _CREDIT_PIPELINE_BLOCKED_STATES = ('done', 'cancel')

    @api.depends('sale_payment_method', 'amount_total', 'credit_diff',
                 'partner_balance_amt', 'credit_days', 'partner_id',
                 'credit_approval_state')
    def _compute_credit_check_blocked(self):
        for order in self:
            order.credit_check_blocked = bool(order._get_credit_check_errors())

    @api.depends('state', 'sale_payment_method', 'credit_approval_state',
                 'credit_check_blocked', 'agm_user_id')
    @api.depends_context('uid')
    def _compute_credit_approval_permissions(self):
        user = self.env.user
        has_agm_group = user.has_group('sale_approval_core.group_sale_agm')
        has_gm_group = user.has_group('gm_credit_approval.group_sale_gm')
        for order in self:
            order.can_request_credit_approval = (
                order.sale_payment_method == 'credit'
                and order.credit_check_blocked
                and order.credit_approval_state in order._CREDIT_REQUESTABLE_STATES
                and order.state not in order._CREDIT_PIPELINE_BLOCKED_STATES
                and has_agm_group
                and order._is_assigned_agm_user(user)
            )
            order.can_credit_approve = (
                order.credit_approval_state == 'waiting'
                and has_gm_group
            )
            order.can_credit_reject = (
                order.credit_approval_state == 'waiting'
                and has_gm_group
            )

    def _get_credit_check_errors(self):
        """Return credit validation messages for this order (no raise)."""
        self.ensure_one()
        if self.sale_payment_method != 'credit':
            return []
        if self.credit_approval_state == 'approved':
            return []
        return self._get_credit_standing_errors()

        # --- OLD LOGIC (kept for fallback; superseded by _get_credit_standing_errors) ---
        # errors = []
        # if self.amount_total > self.credit_diff:
        #     errors.append(_('Total amount is more than credit limit amount.'))
        # if self.partner_balance_amt and self.partner_balance_amt > 0:
        #     unpaid_invoices = self.env['account.move'].search([
        #         ('partner_id', '=', self.partner_id.id),
        #         ('state', '=', 'posted'),
        #         ('amount_residual', '>', 0),
        #         ('type', '=', 'out_invoice'),
        #     ], order='invoice_date_due ASC', limit=1)
        #     if unpaid_invoices:
        #         earliest_invoice = unpaid_invoices[0]
        #         if earliest_invoice.invoice_date_due:
        #             days_overdue = (
        #                 date.today() - earliest_invoice.invoice_date_due
        #             ).days
        #             if self.credit_days and days_overdue > self.credit_days:
        #                 errors.append(_(
        #                     'Customer has overdue invoices. The unpaid invoice '
        #                     '(Invoice: %s, Due Date: %s) is %d days overdue, '
        #                     'which exceeds the allowed credit days (%d days). '
        #                     'Please clear outstanding invoices before creating '
        #                     'new credit sales.'
        #                 ) % (
        #                     earliest_invoice.name or 'N/A',
        #                     earliest_invoice.invoice_date_due.strftime(
        #                         '%Y-%m-%d'
        #                     ),
        #                     days_overdue,
        #                     self.credit_days,
        #                 ))
        # return errors

    def _check_credit_sale_constraints(self):
        to_check = self.filtered(
            lambda o: o.credit_approval_state != 'approved'
        )
        if to_check:
            return super(SaleOrder, to_check)._check_credit_sale_constraints()

    def action_request_credit_approval(self):
        for order in self:
            if order.state in order._CREDIT_PIPELINE_BLOCKED_STATES:
                raise UserError(_(
                    'Credit approval cannot be requested for sale orders '
                    'that are done or cancelled.'
                ))
            if order.sale_payment_method != 'credit':
                raise UserError(_(
                    'Credit approval can only be requested for credit sales.'
                ))
            if order.credit_approval_state == 'approved':
                raise UserError(_(
                    'Credit for this sale order has already been approved.'
                ))
            if order.credit_approval_state == 'waiting':
                raise UserError(_(
                    'Credit approval has already been requested for this '
                    'sale order.'
                ))
            if not order._get_credit_check_errors():
                raise UserError(_(
                    'Credit approval is only required when credit limit or '
                    'credit days checks fail.'
                ))
            if not self.env.user.has_group(
                'sale_approval_core.group_sale_agm'
            ):
                raise AccessError(_(
                    'You do not have the Sales / AGM (Manager) security group.'
                ))
            if not order._is_assigned_agm_user():
                raise AccessError(_(
                    'Only the AGM assigned to this order\'s sales cluster '
                    'can request credit approval.'
                ))
        now = fields.Datetime.now()
        self.write({
            'credit_approval_state': 'waiting',
            'credit_request_user_id': self.env.user.id,
            'credit_request_date': now,
        })
        return True

    def action_credit_approve(self):
        for order in self:
            if order.credit_approval_state != 'waiting':
                raise UserError(_(
                    'Only sale orders waiting for GM credit approval can be '
                    'approved.'
                ))
            if not self.env.user.has_group('gm_credit_approval.group_sale_gm'):
                raise AccessError(_(
                    'You do not have the Sales / GM security group.'
                ))
        now = fields.Datetime.now()
        user = self.env.user
        self.sudo().write({
            'credit_approval_state': 'approved',
            'credit_approver_id': user.id,
            'credit_approval_date': now,
        })
        return True

    def action_credit_reject(self):
        for order in self:
            if order.credit_approval_state != 'waiting':
                raise UserError(_(
                    'Only sale orders waiting for GM credit approval can be '
                    'rejected.'
                ))
            if not self.env.user.has_group('gm_credit_approval.group_sale_gm'):
                raise AccessError(_(
                    'You do not have the Sales / GM security group.'
                ))
        now = fields.Datetime.now()
        user = self.env.user
        self.sudo().write({
            'credit_approval_state': 'rejected',
            'credit_approver_id': user.id,
            'credit_approval_date': now,
        })
        return True

    def action_agm_approve(self):
        self._check_credit_sale_constraints()
        return super().action_agm_approve()

    def action_approve(self):
        self._check_credit_sale_constraints()
        return super().action_approve()
