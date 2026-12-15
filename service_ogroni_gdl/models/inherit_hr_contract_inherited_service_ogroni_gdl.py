from datetime import datetime

from odoo import api, fields, models


class InheritHrContractInheritedServiceOgroniGDL(models.Model):
    _inherit = 'hr.contract'

    @api.onchange('disbursement_type')
    def _onchange_disbursement_type_bank_cash(self):
        if self.disbursement_type == 'cash' or self.disbursement_type == 'bank_cash':
            self.stamp_deduction = 10.00
        else:
            self.stamp_deduction = 0.00


