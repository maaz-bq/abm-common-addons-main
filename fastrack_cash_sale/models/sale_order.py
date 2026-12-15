from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    sale_payment_method = fields.Selection(
        selection=[
            ('cash', 'Cash'),
            ('credit', 'Credit'),
        ],
        string='Payment for this Order',
    )

    approval_bypassed = fields.Boolean(
        string='Approval Bypassed',
        readonly=True,
        copy=False,
    )
    approval_bypass_user_id = fields.Many2one(
        'res.users',
        string='Approval Bypassed By',
        readonly=True,
        copy=False,
    )
    approval_bypass_date = fields.Datetime(
        string='Approval Bypass Date',
        readonly=True,
        copy=False,
    )
    can_cash_fast_track_validate = fields.Boolean(
        compute='_compute_cash_fast_track_permissions',
        string='Can Cash Fast Track Validate',
    )

    @api.depends('state', 'sale_payment_method', 'partner_balance_amt',
                 'amount_total', 'credit_diff', 'credit_days', 'partner_id')
    @api.depends_context('uid')
    def _compute_cash_fast_track_permissions(self):
        user = self.env.user
        has_group = user.has_group(
            'fastrack_cash_sale.group_cash_fast_track'
        )
        for order in self:
            order.can_cash_fast_track_validate = (
                has_group
                and order._is_cash_fast_track_eligible()
            )

    def _is_cash_fast_track_eligible(self):
        self.ensure_one()
        return (
            self.state == 'draft'
            and self.sale_payment_method == 'cash'
            and not self._get_credit_standing_errors()
            # OLD rule: and (self.partner_balance_amt or 0) <= 0
        )

    @api.onchange('sale_payment_method')
    def _onchange_sale_payment_method_fastrack(self):
        for rec in self:
            if not rec.partner_id:
                continue
            rec.credit_amount = rec.partner_id.credit_amount
            rec.credit_days = rec.partner_id.credit_days
            rec.credit_diff = (
                rec.partner_id.credit_amount - rec.partner_balance_amt
            )

    def action_cash_fast_track_validate(self):
        for order in self:
            if not order._is_cash_fast_track_eligible():
                raise UserError(_(
                    'Cash fast-track is only available for draft cash sale '
                    'orders that pass credit limit and credit days checks.'
                ))
            if not self.env.user.has_group(
                'fastrack_cash_sale.group_cash_fast_track'
            ):
                raise AccessError(_(
                    'You do not have permission to fast-track cash sales.'
                ))
        now = fields.Datetime.now()
        user = self.env.user
        self.sudo().write({
            'approval_bypassed': True,
            'approval_bypass_user_id': user.id,
            'approval_bypass_date': now,
            'sale_payment_method': 'cash',
        })
        for order in self:
            order.sudo().message_post(body=_(
                'Approval pipeline bypassed: cash sale passing credit limit '
                'and credit days checks (fast-track validate).'
            ))
        return self.action_confirm()
