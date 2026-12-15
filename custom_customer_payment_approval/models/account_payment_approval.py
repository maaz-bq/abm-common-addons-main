from odoo import fields, models
from odoo.exceptions import UserError


class AccountPaymentApproval(models.Model):
    _name = 'account.payment.approval'
    _description = 'Customer Payment Approval History'
    _order = 'id desc'

    payment_id = fields.Many2one(
        'account.payment',
        required=True,
        ondelete='cascade',
        index=True,
    )
    user_id = fields.Many2one(
        'res.users',
        required=True,
        default=lambda self: self.env.user,
    )
    action = fields.Selection([
        ('submit', 'Submitted'),
        ('approve_team', 'Approved by Accounts Team'),
        ('approve_manager', 'Approved by Accounts Manager'),
        ('reject', 'Rejected'),
        ('return', 'Returned for Correction'),
        ('cancel', 'Cancelled'),
    ], required=True)
    return_target = fields.Selection([
        ('accounts_team', 'Accounts Team'),
        ('sales_officer', 'Sales Officer'),
    ], string='Return Target')
    from_state = fields.Char()
    to_state = fields.Char()
    remarks = fields.Text()
    date = fields.Datetime(default=fields.Datetime.now, required=True)

    def unlink(self):
        raise UserError('Approval history cannot be deleted.')
