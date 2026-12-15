# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.osv import expression


def _flagship_catalog_user(env):
    user = env.user
    if user.has_group('bq_flagship.group_flagship_admin'):
        return False
    if user.has_group('sales_team.group_sale_manager'):
        return False
    return (
        user.has_group('bq_flagship.group_flagship_user')
        or user.has_group('bq_flagship.group_flagship_manager')
    )


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_flagship = fields.Boolean(
        string='Flagship catalog',
        default=False,
        index=True,
        help='Visible to flagship shop users for sales and payments.',
    )

    @api.model
    def create(self, vals):
        vals = dict(vals)
        if self.env.context.get('flagship_partner_form'):
            vals['is_flagship'] = True
            if 'mobile_customer_type' in self._fields:
                vals.setdefault('mobile_customer_type', 'retail')
            vals.setdefault('customer_rank', 1)
        elif vals.get('is_flagship') or self.env.context.get('default_is_flagship'):
            vals['is_flagship'] = True
        return super(ResPartner, self).create(vals)

    @api.model
    def _search(self, args, offset=0, limit=None, order=None, count=False, access_rights_uid=None):
        if _flagship_catalog_user(self.env):
            args = expression.AND([args or [], [('is_flagship', '=', True)]])
        return super(ResPartner, self)._search(
            args, offset=offset, limit=limit, order=order,
            count=count, access_rights_uid=access_rights_uid,
        )