# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductPricelist(models.Model):
    _inherit = 'product.pricelist'

    flagship_shop_id = fields.Many2one('flagship.shop', string='Flagship Shop', copy=False, index=True)

    def _get_partner_pricelist_multi_filter_hook(self):
        user = self.env.user
        if user.has_group('sales_team.group_sale_manager'):
            return super(ProductPricelist, self)._get_partner_pricelist_multi_filter_hook()
        if user.has_group('bq_flagship.group_flagship_admin'):
            return super(ProductPricelist, self)._get_partner_pricelist_multi_filter_hook()
        if (
            user.has_group('bq_flagship.group_flagship_user')
            or user.has_group('bq_flagship.group_flagship_manager')
        ):
            allowed = user.mapped('flagship_shop_ids.pricelist_id')
            # Do not call super(): it reads ``active`` on pricelists blocked by record rules.
            return self.filtered(lambda p: p in allowed and p.active)
        return super(ProductPricelist, self)._get_partner_pricelist_multi_filter_hook()

    @api.constrains('flagship_shop_id')
    def _check_single_shop_pricelist(self):
        for pricelist in self.filtered('flagship_shop_id'):
            dup = self.search([
                ('flagship_shop_id', '=', pricelist.flagship_shop_id.id),
                ('id', '!=', pricelist.id),
            ], limit=1)
            if dup:
                raise ValidationError(_(
                    'Only one pricelist can be linked to flagship shop %s.'
                ) % pricelist.flagship_shop_id.name)