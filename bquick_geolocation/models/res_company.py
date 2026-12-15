# Copyright 2026
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import base64
import hashlib
import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:
    Fernet = None
    InvalidToken = Exception


class ResCompany(models.Model):
    _inherit = 'res.company'

    bquick_map_provider = fields.Selection(
        [
            ('leaflet_osm', 'OpenStreetMap (Leaflet)'),
            ('google_maps', 'Google Maps'),
        ],
        string='Map Provider',
        default='leaflet_osm',
        required=True,
        help='Select which map provider to use in Bquick map views.',
    )

    override = fields.Boolean(
        string='Override Location',
        default=False,
        help='If enabled and Google Maps is the map provider, city/country from the mobile app are replaced with Google reverse-geocoded values.',
    )

    bquick_google_maps_api_key_ciphertext = fields.Binary(
        string='Encrypted Google Maps API key',
        attachment=False,
        groups='base.group_system',
    )
    bquick_google_maps_api_key_configured = fields.Boolean(
        string='Google Maps API key configured',
        compute='_compute_bquick_google_maps_api_key_status',
    )
    bquick_google_maps_api_key_hint = fields.Char(
        string='Google Maps API key status',
        compute='_compute_bquick_google_maps_api_key_status',
    )
    bquick_google_maps_api_key_upload = fields.Char(
        string='Google Maps API key',
        compute='_compute_bquick_google_maps_api_key_upload',
        inverse='_inverse_bquick_google_maps_api_key_upload',
        store=False,
        groups='base.group_system',
    )
    bquick_google_maps_clear_api_key = fields.Boolean(
        string='Clear Google Maps API key',
        compute='_compute_bquick_google_maps_clear_api_key',
        inverse='_inverse_bquick_google_maps_clear_api_key',
        store=False,
        groups='base.group_system',
    )

    bquick_geocode_provider = fields.Selection(
        [
            ('nominatim', 'OpenStreetMap Nominatim'),
        ],
        string='Geocode Provider',
        default='nominatim',
        required=True,
        help='Provider used for forward geocoding (address → coordinates).',
    )
    bquick_default_radius_km = fields.Float(
        string='Default Radius (km)',
        default=2.0,
        help='Default radius used for area search maps.',
    )

    bquick_geocode_cache_ttl_days = fields.Integer(
        string='Geocode Cache TTL (days)',
        default=30,
        help='How many days a cached geocode entry is considered fresh. Set 0 to never expire.',
    )

    @api.depends('bquick_google_maps_api_key_ciphertext')
    def _compute_bquick_google_maps_api_key_status(self):
        for company in self:
            configured = bool(company.bquick_google_maps_api_key_ciphertext)
            company.bquick_google_maps_api_key_configured = configured
            company.bquick_google_maps_api_key_hint = (
                _('API key stored (hidden)')
                if configured
                else _('No API key configured')
            )

    def _compute_bquick_google_maps_api_key_upload(self):
        for company in self:
            company.bquick_google_maps_api_key_upload = False

    def _inverse_bquick_google_maps_api_key_upload(self):
        for company in self:
            if company.bquick_google_maps_clear_api_key:
                continue
            api_key = (company.bquick_google_maps_api_key_upload or '').strip()
            if api_key:
                company._bquick_store_google_maps_api_key(api_key)

    def _compute_bquick_google_maps_clear_api_key(self):
        for company in self:
            company.bquick_google_maps_clear_api_key = False

    def _inverse_bquick_google_maps_clear_api_key(self):
        for company in self:
            api_key = (company.bquick_google_maps_api_key_upload or '').strip()
            if api_key:
                company._bquick_store_google_maps_api_key(api_key)
            elif company.bquick_google_maps_clear_api_key:
                company.bquick_google_maps_api_key_ciphertext = False
                _logger.info(
                    'bquick_geolocation: cleared Google Maps API key for company %s',
                    company.display_name,
                )

    @api.model
    def _bquick_get_fernet(self):
        if Fernet is None:
            raise UserError(
                _(
                    "Python package 'cryptography' is required to store Google Maps "
                    "API keys (pip install cryptography)."
                )
            )
        secret = (
            self.env['ir.config_parameter']
            .sudo()
            .get_param('database.secret')
        )
        if not secret:
            raise UserError(
                _(
                    'database.secret is not set; cannot encrypt Google Maps API keys. '
                    'Restart Odoo or set database.secret first.'
                )
            )
        digest = hashlib.sha256(secret.encode()).digest()
        key = base64.urlsafe_b64encode(digest)
        return Fernet(key)

    def _bquick_store_google_maps_api_key(self, api_key):
        self.ensure_one()
        api_key = (api_key or '').strip()
        if not api_key:
            return
        fernet = self._bquick_get_fernet()
        token = fernet.encrypt(api_key.encode('utf-8'))
        self.write({'bquick_google_maps_api_key_ciphertext': token})
        _logger.info(
            'bquick_geolocation: stored encrypted Google Maps API key for company %s',
            self.display_name,
        )

    def get_google_maps_api_key(self):
        """Return decrypted Google Maps API key for this company, or False."""
        self.ensure_one()
        if not self.bquick_google_maps_api_key_ciphertext:
            return False
        try:
            fernet = self._bquick_get_fernet()
            plaintext = fernet.decrypt(self.bquick_google_maps_api_key_ciphertext)
            return plaintext.decode('utf-8').strip() or False
        except InvalidToken:
            _logger.error(
                'bquick_geolocation: cannot decrypt Google Maps API key for company %s '
                '(wrong database.secret?)',
                self.display_name,
            )
            return False
