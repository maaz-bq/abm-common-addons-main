# -*- coding: utf-8 -*-
import json
import os
import time

import requests

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.vat_management.models.vat_api_http import generate_totp, totp_secret_from_env


@tagged('post_install', '-at_install', 'vat_management', 'vat_live')
class TestVatApiLive(TransactionCase):
    """Calls the real VAT app (requires TOTP_SECRET and network)."""

    def test_live_unit_post_returns_201(self):
        secret = totp_secret_from_env()
        if not secret:
            self.skipTest('TOTP_SECRET is not set in the Odoo process environment.')

        config = self.env['vat.api.config'].search([('active', '=', True)], limit=1)
        self.assertTrue(config, 'No active vat.api.config record.')
        base = (config.base_url or '').rstrip('/')
        path = config._get_endpoint_for('unit')
        url = '%s%s' % (base, path)

        unit_code = 'LIVE-UOM-%s-%s' % (self.env.cr.dbname, int(time.time()))
        payload = [{
            'UNITCODE': unit_code,
            'UNITNAME': 'Live test unit',
            'STTS_FLAG': 0,
        }]
        headers = {
            'Content-Type': 'application/json',
            'X-TOTP-Code': generate_totp(secret),
        }
        response = requests.post(
            url,
            data=json.dumps(payload),
            headers=headers,
            timeout=config.timeout or 30,
            verify=config.verify_ssl,
        )
        self.assertIn(
            response.status_code,
            (201, 409),
            'Unexpected HTTP %s: %s' % (response.status_code, response.text[:500]),
        )
        if response.status_code == 201:
            body = response.json()
            self.assertTrue(body.get('ok'))
            self.env['vat.api.sent.code'].sudo().mark_codes('unit', [unit_code])
