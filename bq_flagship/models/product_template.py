# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.osv import expression

from .res_partner import _flagship_catalog_user


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_flagship = fields.Boolean(
        string='Flagship product',
        default=False,
        index=True,
        help='When enabled, this product can be sold on flagship shop sales orders.',
    )

    @api.model
    def _search(self, args, offset=0, limit=None, order=None, count=False, access_rights_uid=None):
        if _flagship_catalog_user(self.env):
            args = expression.AND([args or [], [('is_flagship', '=', True)]])
        return super(ProductTemplate, self)._search(
            args, offset=offset, limit=limit, order=order,
            count=count, access_rights_uid=access_rights_uid,
        )