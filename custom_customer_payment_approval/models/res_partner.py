from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _user_is_approval_support(self):
        return self.env.user.has_group(
            'custom_customer_payment_approval.group_payment_approval_support'
        )

    def _check_create_so_partner_access(self, partners):
        if self._user_is_approval_support():
            return
        return super()._check_create_so_partner_access(partners)

    def _check_create_so_territory_assignment(self, territory):
        if self._user_is_approval_support():
            return
        return super()._check_create_so_territory_assignment(territory)
