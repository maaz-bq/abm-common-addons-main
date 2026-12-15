from odoo import models, fields, api


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    state = fields.Selection(selection_add=[
        ('approve1', 'Approved by Audit'),
    ])

    def action_approve(self):
        """Approve the sale order - changes state from agm_approved to approve1"""
        self.sudo().write({'state': 'approve1'})
        return True

    def action_validate(self):
        """Validate the sale order - calls action_confirm to move from approve1 to done"""
        # Call the original action_confirm method
        return super().action_confirm()