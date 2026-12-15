# -*- coding: utf-8 -*-
from odoo import api, fields, models

from .s2s_password import confirm_password


class S2SOutboundEdit(models.TransientModel):
    _name = 's2s.outbound.edit'
    _description = 'Edit outbound peer'

    outbound_id = fields.Many2one('s2s.outbound', required=True, ondelete='cascade')
    instance_id = fields.Many2one(
        's2s.instance',
        required=True,
        string='Instance',
        domain=[('is_this_database', '=', False)],
    )
    token_input = fields.Char(
        string='Bearer token',
        help='Paste a new token to replace the current one. Leave empty to keep it.',
    )
    active = fields.Boolean(string='Active')
    password = fields.Char(string='Your password')

    @api.model
    def default_get(self, fields_list):
        values = super(S2SOutboundEdit, self).default_get(fields_list)
        outbound = self.env['s2s.outbound'].browse(
            values.get('outbound_id') or self.env.context.get('default_outbound_id')
        )
        if outbound:
            values.setdefault('outbound_id', outbound.id)
            values.setdefault('instance_id', outbound.instance_id.id)
            values.setdefault('active', outbound.active)
        return values

    def action_confirm(self):
        self.ensure_one()
        confirm_password(self.env, self.password)
        self.password = False
        vals = {
            'instance_id': self.instance_id.id,
            'active': self.active,
        }
        raw = (self.token_input or '').strip()
        if raw:
            vals['token_input'] = raw
        self.token_input = False
        self.outbound_id.with_context(s2s_password_confirmed=True).write(vals)
        return {'type': 'ir.actions.act_window_close'}
