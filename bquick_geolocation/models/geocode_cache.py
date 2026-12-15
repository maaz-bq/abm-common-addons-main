# Copyright 2026
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import re

from odoo import api, fields, models


class BquickGeocodeCache(models.Model):
    _name = 'bquick.geocode.cache'
    _description = 'Bquick Geocode Cache'
    _order = 'last_chosen desc, fetched_at desc, id desc'

    provider = fields.Selection(
        [
            ('nominatim', 'OpenStreetMap Nominatim'),
        ],
        string='Provider',
        required=True,
        default='nominatim',
        index=True,
    )
    place_id = fields.Char(string='Place ID', index=True)
    display_name = fields.Text(string='Display Name', required=True)
    display_name_norm = fields.Char(string='Display Name (normalized)', index=True)

    lat = fields.Float(string='Latitude')
    lon = fields.Float(string='Longitude')

    fetched_at = fields.Datetime(string='Fetched At', index=True)
    last_chosen = fields.Datetime(string='Last Chosen', index=True)
    chosen_count = fields.Integer(string='Chosen Count', default=0)

    _sql_constraints = [
        ('uniq_provider_place', 'unique(provider, place_id)', 'Duplicate place for provider.'),
    ]

    @api.model
    def _normalize_text(self, text):
        s = (text or '').strip().lower()
        s = re.sub(r'\s+', ' ', s)
        return s

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(v) for v in vals_list]
        for vals in vals_list:
            if not vals.get('display_name_norm') and vals.get('display_name'):
                vals['display_name_norm'] = self._normalize_text(vals['display_name'])
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if 'display_name' in vals and 'display_name_norm' not in vals:
            vals['display_name_norm'] = self._normalize_text(vals.get('display_name'))
        return super().write(vals)

