# -*- coding: utf-8 -*-
from odoo import api, fields, models


def _flagship_app_user(env):
    """Any Flagship app role (User, Manager, or Admin — they are not nested)."""
    user = env.user
    return (
        user.has_group('bq_flagship.group_flagship_user')
        or user.has_group('bq_flagship.group_flagship_manager')
        or user.has_group('bq_flagship.group_flagship_admin')
    )


class ResUsers(models.Model):
    _inherit = 'res.users'

    flagship_shop_ids = fields.Many2many(
        'flagship.shop', 'flagship_shop_users_rel', 'user_id', 'shop_id',
        string='Flagship Shops',
        groups='bq_flagship.group_flagship_admin',
    )
    flagship_location_ids = fields.Many2many(
        'stock.location', compute='_compute_flagship_location_ids',
        string='Flagship Location Roots', store=False,
    )

    @api.depends('flagship_shop_ids', 'flagship_shop_ids.view_location_id')
    def _compute_flagship_location_ids(self):
        for user in self:
            user.flagship_location_ids = user.flagship_shop_ids.mapped('view_location_id')