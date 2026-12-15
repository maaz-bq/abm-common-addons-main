# -*- coding: utf-8 -*-
from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    is_track_location = fields.Boolean(
        string='Track Location?',
        default=False,
        help='When enabled, the mobile app may save GPS movement to employee location tracks.',
    )
