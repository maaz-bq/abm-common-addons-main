# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
# Adds "Track in Assembly" to conversion standard raw material lines.
# When product tracking is 'serial' or 'lot', track_in_assembly is True; else False.

from odoo import api, fields, models


class SingleLineMo2StdRmLine(models.Model):
    _inherit = 'single.line.mo2.std.rm.line'

    track_in_assembly = fields.Boolean(
        'Track in Assembly',
        compute='_compute_track_in_assembly',
        store=True,
        readonly=False,
    )

    @api.depends('product_id', 'product_id.tracking')
    def _compute_track_in_assembly(self):
        for line in self:
            if line.product_id:
                line.track_in_assembly = line.product_id.tracking in ('serial', 'lot')
            else:
                line.track_in_assembly = False
