# -*- coding: utf-8 -*-
"""Sync validated routes for existing territory SO assignments."""


def migrate(cr, version):
    if not version:
        return

    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    territories = env["sale.territory"].search([("so_employee_id", "!=", False)])
    if territories:
        territories._sync_so_route_assignments({})
