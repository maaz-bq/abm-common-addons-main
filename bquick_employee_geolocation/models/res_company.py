# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    bquick_location_track_same_radius_m = fields.Float(
        string='Ignore repeat GPS within (meters)',
        default=20.0,
        help=(
            'If the employee\'s phone reports a position within this many meters of their '
            'last recorded position, Odoo will not save another location point. '
            'Increase the value if you see too many points at the same place; '
            'decrease it if real moves are not being recorded. '
            'Enter 0 to save every GPS update.'
        ),
    )
