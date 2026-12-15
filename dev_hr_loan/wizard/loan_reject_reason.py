from odoo import fields, models, _


class loan_reject_reason(models.TransientModel):
    _name = "loan.reject.reason"
    _description = "loan.reject.reason"

    reason = fields.Text('Reason', required="1")
    
    def reject_loan(self):
        active_ids = self._context.get('active_ids')
        loan_ids = self.env['employee.loan'].browse(active_ids)
        for loan in loan_ids:
            loan.reject_reason = self.reason
            if loan.state == 'request':
                loan.dep_manager_reject_loan()
            if loan.state == 'dep_approval':
                loan.hr_manager_reject_loan()
        return True


class skip_installment_reject_reason(models.TransientModel):
    _name = "skip.installment.reject.reason"
    _description = "skip.installment.reject.reason"
    
    reason = fields.Text('Reason', required="1")
    
    def reject_skip_installment(self):
        active_ids = self._context.get('active_ids')
        installment_ids = self.env['dev.skip.installment'].browse(active_ids)
        for installment in installment_ids:
            installment.reject_reason = self.reason
            if installment.state == 'request':
                installment.dep_reject_skip_installment()
            if installment.state == 'approve':
                installment.hr_reject_skip_installment()
        return True

