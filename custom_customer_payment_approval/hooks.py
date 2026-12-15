# -*- coding: utf-8 -*-
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)


def post_init_hook(cr, registry):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _assign_demo_payment_defaults(env)
    _ensure_demo_users_passwords(env)
    _sync_terminal_approval_states(env)


def _sync_terminal_approval_states(env):
    """Align internal accounting state for legacy rejected/cancelled SOP rows."""
    payments = env['account.payment'].sudo().search([
        ('requires_approval', '=', True),
        ('approval_state', 'in', ['rejected', 'cancelled']),
        ('state', '=', 'draft'),
    ])
    if payments:
        payments.with_context(cpa_approval_workflow_write=True).write({
            'state': 'cancelled',
        })
        _logger.info(
            'Customer Payment Approval: synced accounting state to cancelled '
            'for %s terminal payment(s).',
            len(payments),
        )


def _assign_demo_payment_defaults(env):
    Payment = env['account.payment'].sudo()
    journal = env['account.journal'].search([
        ('type', 'in', ('bank', 'cash')),
        ('company_id', '=', env.company.id),
    ], limit=1)
    if not journal:
        _logger.warning(
            'Customer Payment Approval demo: no bank/cash journal found.'
        )
        return
    method = journal.inbound_payment_method_ids[:1]
    payments = Payment.search([
        ('requires_approval', '=', True),
        ('communication', 'like', 'CPA-DEMO-%'),
    ])
    for payment in payments:
        vals = {}
        if not payment.journal_id:
            vals['journal_id'] = journal.id
        if method and not payment.payment_method_id:
            vals['payment_method_id'] = method.id
        if not payment.credit_account and 'CPA-DEMO-02' not in (payment.communication or ''):
            partner = payment.partner_id
            if getattr(partner, 'customer_advance_account_id', False):
                vals['credit_account'] = partner.customer_advance_account_id.id
        if vals:
            payment.write(vals)


def _ensure_demo_users_passwords(env):
    logins = [
        'cpa_demo_sales_officer',
        'cpa_demo_accounts_team',
        'cpa_demo_accounts_manager',
    ]
    for login in logins:
        user = env['res.users'].sudo().search([('login', '=', login)], limit=1)
        if user:
            user.write({'password': 'cpa_demo'})
