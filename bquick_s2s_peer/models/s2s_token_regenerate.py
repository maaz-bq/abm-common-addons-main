# -*- coding: utf-8 -*-
from odoo import fields, models

from .s2s_password import confirm_password


class S2STokenRegenerate(models.TransientModel):
    _name = 's2s.token.regenerate'
    _description = 'Confirm S2S token regeneration'

    inbound_id = fields.Many2one('s2s.inbound', required=True)
    password = fields.Char(string='Your password')

    def action_confirm(self):
        self.ensure_one()
        confirm_password(self.env, self.password)
        self.password = False
        return self.inbound_id.with_context(
            s2s_password_confirmed=True,
        )._issue_token()
