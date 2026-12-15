# -*- coding: utf-8 -*-
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

_OBSOLETE_RULE_XMLIDS = [
    'custom_customer_payment_approval.account_payment_approval_rule_accounts_team_all',
    'custom_customer_payment_approval.account_payment_approval_rule_accounts_manager_all',
]


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in _OBSOLETE_RULE_XMLIDS:
        rule = env.ref(xmlid, raise_if_not_found=False)
        if rule:
            rule.unlink()
            _logger.info('CPA: removed obsolete record rule %s', xmlid)
