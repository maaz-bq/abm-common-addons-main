from odoo import _, models


class PaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    def create_payments(self):
        """Create the payments in draft and hand them to the SOP workflow."""
        Payment = self.env['account.payment'].with_context(
            active_ids=None, active_model=None, active_id=None,
        )
        payments = Payment.create(self.get_payments_vals())

        action_vals = {
            'name': _('Payments'),
            'domain': [('id', 'in', payments.ids)],
            'res_model': 'account.payment',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(payments) == 1:
            action_vals.update({'res_id': payments[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals
