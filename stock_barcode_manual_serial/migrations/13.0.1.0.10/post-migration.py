# -*- coding: utf-8 -*-
from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Restore receipt auto-mode lot settings broken by earlier module versions."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    picking_types = env['stock.picking.type'].search([
        ('code', '=', 'incoming'),
        ('serial_assignment_mode', '=', 'auto'),
    ])
    if picking_types:
        settings = env['stock.picking.type']._auto_serial_scan_operation_settings(
            'incoming')
        picking_types.write(settings)
