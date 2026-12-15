# -*- coding: utf-8 -*-
from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Refresh stored lot location from current quants after recompute hook fix."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    lots = env['stock.production.lot'].search([])
    if lots:
        lots._compute_location_id()
