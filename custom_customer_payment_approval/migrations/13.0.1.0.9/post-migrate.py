# -*- coding: utf-8 -*-
from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    payments = env['account.payment'].sudo().search([
        ('requires_approval', '=', True),
        ('approval_state', 'in', ['rejected', 'cancelled']),
        ('state', '=', 'draft'),
    ])
    if payments:
        payments.with_context(cpa_approval_workflow_write=True).write({
            'state': 'cancelled',
        })
