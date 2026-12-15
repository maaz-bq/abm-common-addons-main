# -*- coding: utf-8 -*-
from odoo import fields, models


class S2STokenReveal(models.TransientModel):
    _name = 's2s.token.reveal'
    _description = 'S2S token reveal'

    inbound_id = fields.Many2one('s2s.inbound', required=True, readonly=True)
    instance_code = fields.Char(related='inbound_id.instance_code', readonly=True)
    token = fields.Char(readonly=True)
