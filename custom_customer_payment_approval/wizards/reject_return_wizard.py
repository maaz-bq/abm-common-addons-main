from odoo import api, fields, models, _
from odoo.exceptions import UserError


class AccountPaymentRejectReturnWizard(models.TransientModel):
    _name = 'account.payment.reject.return.wizard'
    _description = 'Reject or Return Customer Payment'

    payment_id = fields.Many2one(
        'account.payment',
        required=True,
        readonly=True,
    )
    action_type = fields.Selection([
        ('reject', 'Reject'),
        ('return_team', 'Return to Sales Officer'),
        ('return_manager', 'Return for Correction'),
    ], required=True)
    return_target = fields.Selection([
        ('accounts_team', 'Accounts Team'),
        ('sales_officer', 'Sales Officer'),
    ], string='Return To', default='sales_officer')
    remarks = fields.Text(string='Remarks', required=True)

    @api.onchange('action_type')
    def _onchange_action_type(self):
        if self.action_type == 'return_manager':
            self.return_target = self.return_target or 'sales_officer'
        elif self.action_type == 'return_team':
            self.return_target = 'sales_officer'

    def action_confirm(self):
        self.ensure_one()
        if not self.remarks:
            raise UserError(_('Please enter remarks.'))
        payment = self.payment_id
        if self.action_type == 'reject':
            payment.process_reject(remarks=self.remarks)
        elif self.action_type == 'return_team':
            payment.process_return_team(remarks=self.remarks)
        elif self.action_type == 'return_manager':
            if not self.return_target:
                raise UserError(_('Please select who should handle the correction.'))
            payment.process_return_manager(
                remarks=self.remarks,
                return_target=self.return_target,
            )
        return {'type': 'ir.actions.act_window_close'}
