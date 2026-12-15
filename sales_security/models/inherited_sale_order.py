from odoo import api, fields, models
from odoo.exceptions import AccessError

from .create_so_territory_mixin import CreateSoTerritoryMixin


class InheritedSaleOrderInheritCustomSale(CreateSoTerritoryMixin, models.Model):
    _inherit = 'sale.order'

    @api.model
    def create(self, vals):
        if vals.get('partner_id') and self._user_is_create_so_officer():
            partner = self.env['res.partner'].browse(vals['partner_id'])
            self._check_create_so_partner_access(partner)
        return super(InheritedSaleOrderInheritCustomSale, self).create(vals)

    # States where only designated approvers (RSM/AGM/Audit/Accounting) may edit.
    _SALE_ORDER_PIPELINE_STATES = ('rsm_approved', 'agm_approved', 'approve1')

    def _sale_order_user_may_edit(self):
        """Use sale_approval_core policy when installed, else legacy approve1 rule."""
        self.ensure_one()
        if hasattr(self.__class__, '_user_can_edit_order'):
            return self._user_can_edit_order()
        if self.state == 'approve1':
            return self.env.user.has_group(
                'sales_security.group_sale_order_accounting_clearance'
            )
        return self.state == 'draft' and self.env.user.has_group(
            'sales_security.group_create_so'
        )

    def write(self, vals):
        if self.env.su:
            return super(InheritedSaleOrderInheritCustomSale, self).write(vals)
        if 'partner_id' in vals and self._user_is_create_so_officer():
            partner = self.env['res.partner'].browse(vals['partner_id'])
            self._check_create_so_partner_access(partner)
        if self._user_is_create_so_officer():
            self._check_create_so_partner_access(self.mapped('partner_id'))
        if 'pricelist_id' in vals and not self.env.user.has_group(
                'sales_security.group_sale_order_accounting_clearance'):
            raise AccessError(
                'Only users with Accounting Clearance can change the Pricelist on a sale order.'
            )

        orders_pipeline = self.filtered(
            lambda o: o.state in self._SALE_ORDER_PIPELINE_STATES
        )
        for order in orders_pipeline:
            if not order._sale_order_user_may_edit():
                raise AccessError(
                    'You do not have permission to edit this sale order in its '
                    'current approval state.'
                )

        # Sales Officer (Create SO): edit only while quotation is still draft.
        if self.env.user.has_group('sales_security.group_create_so'):
            for order in self.filtered(lambda o: o.state != 'draft'):
                if not order._sale_order_user_may_edit():
                    raise AccessError(
                        'Sales officers cannot edit sale orders after they have '
                        'been submitted for approval.'
                    )

        return super(InheritedSaleOrderInheritCustomSale, self).write(vals)

    def action_confirm(self):
        
        # user = self.env.user
        # res = super(InheritedSaleOrderInheritCustomSale, self.sudo().with_context(force_user=user.id)).action_confirm()
        res = super(InheritedSaleOrderInheritCustomSale, self.sudo()).action_confirm()
        return res
