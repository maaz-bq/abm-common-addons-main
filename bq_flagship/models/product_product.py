# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.addons.stock.models.product import Product as StockProduct
from odoo.osv import expression

from .res_partner import _flagship_catalog_user


class ProductProduct(models.Model):
    _inherit = 'product.product'

    is_flagship = fields.Boolean(
        related='product_tmpl_id.is_flagship',
        readonly=True,
    )

    @api.model
    def _search(self, args, offset=0, limit=None, order=None, count=False, access_rights_uid=None):
        if _flagship_catalog_user(self.env):
            args = expression.AND([args or [], [('product_tmpl_id.is_flagship', '=', True)]])
        return super(ProductProduct, self)._search(
            args, offset=offset, limit=limit, order=order,
            count=count, access_rights_uid=access_rights_uid,
        )

    def _compute_quantities_dict(self, lot_id, owner_id, package_id, from_date=False, to_date=False):
        """Shop users have no mrp.bom ACL; skip phantom-kit math from MRP."""
        user = self.env.user
        if (
            user.has_group('bq_flagship.group_flagship_user')
            and not user.has_group('stock.group_stock_user')
        ):
            return StockProduct._compute_quantities_dict(
                self,
                lot_id,
                owner_id,
                package_id,
                from_date=from_date,
                to_date=to_date,
            )
        return super(ProductProduct, self)._compute_quantities_dict(
            lot_id,
            owner_id,
            package_id,
            from_date=from_date,
            to_date=to_date,
        )