# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SslSmsConfig(models.Model):
    _name = 'ssl.sms.config'
    _description = 'SSL Wireless SMS Gateway Configuration'
    _rec_name = 'sid'

    active = fields.Boolean(default=True)
    api_token = fields.Char(
        string='API Token',
        required=True,
        help='API token provided by SSL Wireless for authentication.'
    )
    sid = fields.Char(
        string='Sender ID (SID)',
        required=True,
        size=20,
        help='Unique brand/masking name provided by SSL (max 20 chars).'
    )
    base_url = fields.Char(
        string='Base URL',
        required=True,
        help='SSL API base domain, e.g. https://api.sslwireless.com (no trailing slash).'
    )
    api_path = fields.Char(
        string='API Path',
        default='/api/v3/send-sms',
        help='Path to the send-sms endpoint. Use default unless SSL gave you a different path. If you get 404, try /v3/send-sms or ask SSL for the exact URL.'
    )
    test_mobile = fields.Char(
        string='Test Mobile Number',
        help='Optional phone number used when clicking "Test Connection". If empty, the current user\'s mobile is used.'
    )

    @api.model
    def get_config(self):
        """Return the active SSL SMS config record. Raises UserError if none found."""
        config = self.sudo().search([('active', '=', True)], limit=1)
        if not config:
            raise UserError(_(
                'No SSL SMS Gateway configuration found. '
                'Please create one under Settings → Technical → SSL SMS Gateway.'
            ))
        return config

    def test_connection(self):
        """Send a test SMS using the configured gateway (to test mobile or current user's mobile)."""
        self.ensure_one()
        test_number = self.test_mobile or self.env.user.mobile or self.env.user.partner_id.mobile
        if not test_number:
            raise UserError(_('Set a Test Mobile Number above, or set your mobile on your user/partner to send a test SMS.'))
        self.env['sms.api'].sudo().custom_send_ssl_sms_api(test_number, _('Test SMS from Odoo SSL Gateway.'))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Test SMS Sent'),
                'message': _('Test SMS was sent successfully to %s.') % test_number,
                'type': 'success',
                'sticky': False,
            }
        }
