# -*- coding: utf-8 -*-
"""Backfill customer visits for existing schedule lines from route points."""


def migrate(cr, version):
    if not version:
        return
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    lines = env["route.schedule.line"].search([("route_id", "!=", False)])
    if lines:
        lines._sync_visits_from_route()
