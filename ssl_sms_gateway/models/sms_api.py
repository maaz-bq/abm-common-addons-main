# -*- coding: utf-8 -*-

import json
import logging
import re
import uuid
from datetime import datetime

import requests

from odoo import api, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class SmsApi(models.AbstractModel):
    _inherit = 'sms.api'

    @api.model
    def _normalize_msisdn(self, number):
        """Normalize mobile to Bangladesh format 880XXXXXXXXXX (13 digits)."""
        if not number:
            return None
        digits = re.sub(r'\D', '', str(number))
        if len(digits) == 11 and digits[0] in ('0', '1'):
            return '88' + digits
        if len(digits) >= 11:
            return '88' + digits[-11:]
        return None

    @api.model
    def _generate_csms_id(self):
        """Generate unique client reference per SMS (unique per day, max 20 alphanumeric)."""
        # Date + short random to stay within 20 chars and avoid duplicates per day
        part = datetime.utcnow().strftime('%Y%m%d%H%M%S') + uuid.uuid4().hex[:4]
        return part[:20]

    @api.model
    def custom_send_ssl_sms_api(self, numbers, message):
        """
        Send SMS via SSL Wireless Push SMS API v3 (Single SMS).

        :param numbers: single mobile string or list; only first number is used for single-SMS.
        :param message: SMS body (max 1000 chars; Unicode supported).
        :return: 'success:' + reference_id on success.
        :raises UserError: on missing config, invalid number, or API failure.
        """
        config = self.env['ssl.sms.config'].get_config()
        mobile = numbers[0] if isinstance(numbers, (list, tuple)) else numbers
        msisdn = self._normalize_msisdn(mobile)
        if not msisdn:
            raise UserError(_('Invalid or missing mobile number: %s') % mobile)

        path = (config.api_path or '/api/v3/send-sms').strip() or '/api/v3/send-sms'
        if not path.startswith('/'):
            path = '/' + path
        url = (config.base_url or '').rstrip('/') + path
        payload = {
            'api_token': config.api_token,
            'sid': (config.sid or '')[:20],
            'msisdn': msisdn,
            'sms': (message or '')[:1000],
            'csms_id': self._generate_csms_id(),
        }

        try:
            response = requests.post(
                url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=30,
            )
        except requests.RequestException as e:
            _logger.exception('SSL SMS Gateway request failed: %s', e)
            raise UserError(_('Failed to connect to SSL SMS Gateway: %s') % str(e)) from e

        text = (response.text or '').strip()

        # 404 or other non-JSON response (e.g. "404 Oops! Requested resource not found.")
        if response.status_code == 404:
            raise UserError(
                _('SSL SMS Gateway returned 404 Not Found. The endpoint path may be wrong. Current URL: %(url)s. Try changing "API Path" in config (e.g. to /v3/send-sms) or confirm the full API URL with SSL Wireless. Response: %(body)s')
                % {'url': url, 'body': text[:150] if text else _('(empty)')}
            )

        if not text:
            raise UserError(_('SSL SMS Gateway returned an empty response. Check the Base URL (e.g. https://api.sslwireless.com).'))

        if text.lower().startswith('<'):
            _logger.warning('SSL SMS Gateway returned HTML (status=%s): %s', response.status_code, text[:500])
            raise UserError(
                _('SSL SMS Gateway returned a web page instead of JSON. Check that Base URL is the API domain (e.g. https://api.sslwireless.com), not a login or portal page. Response starts with: %s')
                % text[:80]
            )

        try:
            data = json.loads(text)
        except ValueError as e:
            _logger.exception('SSL SMS Gateway invalid response: %s', response.text)
            snippet = text[:200].replace('\n', ' ')
            raise UserError(
                _('Invalid response from SSL SMS Gateway: %(error)s. Server replied: %(snippet)s')
                % {'error': str(e), 'snippet': snippet or _('(empty)')}
            ) from e

        status = data.get('status', '')
        status_code = data.get('status_code', 0)
        error_message = data.get('error_message', '') or _('Unknown error')
        smsinfo = data.get('smsinfo') or []

        if status != 'SUCCESS' or status_code != 200:
            raise UserError(_('SSL SMS Gateway error (code %s): %s') % (status_code, error_message))

        if smsinfo and smsinfo[0].get('sms_status') != 'SUCCESS':
            msg = smsinfo[0].get('status_message') or error_message
            raise UserError(_('SMS delivery failed: %s') % msg)

        ref = smsinfo[0].get('reference_id', '') if smsinfo else ''
        return 'success:' + ref
