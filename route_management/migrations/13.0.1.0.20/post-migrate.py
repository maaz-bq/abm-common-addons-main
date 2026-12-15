# -*- coding: utf-8 -*-
"""Clear sales officers from draft routes and resync territory SO assignments."""


def migrate(cr, version):
    if not version:
        return

    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    draft_routes = env["route.route"].search([
        ("state", "!=", "validated"),
        ("employee_ids", "!=", False),
    ])
    if draft_routes:
        draft_routes.write({"employee_ids": [(5, 0, 0)]})

    territories = env["sale.territory"].search([("so_employee_id", "!=", False)])
    if territories:
        territories._sync_so_route_assignments({})
