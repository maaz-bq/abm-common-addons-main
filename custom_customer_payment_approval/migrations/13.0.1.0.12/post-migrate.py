# -*- coding: utf-8 -*-
import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

_CODE_BY_XMLID = {
    'custom_customer_payment_approval.sms_template_payment_submitted': 'payment_submitted',
    'custom_customer_payment_approval.sms_template_payment_approved': 'payment_approved',
    'custom_customer_payment_approval.sms_template_payment_rejected': 'payment_rejected',
}


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Template = env['sms.template'].sudo()
    for xmlid, code in _CODE_BY_XMLID.items():
        template = env.ref(xmlid, raise_if_not_found=False)
        if not template:
            existing = Template.search([('cpa_template_code', '=', code)], limit=1)
            if existing:
                _logger.info(
                    'CPA SMS: template code %s already assigned to id=%s',
                    code, existing.id,
                )
            continue
        if template.cpa_template_code:
            continue
        vals = {'cpa_template_code': code}
        if vals:
            template.write(vals)
            _logger.info(
                'CPA SMS: synced template id=%s with code %s',
                template.id, code,
            )
