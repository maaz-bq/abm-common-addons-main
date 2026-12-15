# -*- coding: utf-8 -*-
from odoo import api, fields, models

from .s2s_password import confirm_password


class S2SInboundEdit(models.TransientModel):
    _name = 's2s.inbound.edit'
    _description = 'Edit inbound peer'

    inbound_id = fields.Many2one('s2s.inbound', required=True, ondelete='cascade')
    instance_id = fields.Many2one(
        's2s.instance',
        required=True,
        string='Instance',
        domain=[('is_this_database', '=', False)],
    )
    user_id = fields.Many2one('res.users', string='Technical user', required=True)
    allowed_ips = fields.Char(string='Allowed addresses')
    active = fields.Boolean(string='Active')
    password = fields.Char(string='Your password')

    @api.model
    def default_get(self, fields_list):
        values = super(S2SInboundEdit, self).default_get(fields_list)
        inbound = self.env['s2s.inbound'].browse(
            values.get('inbound_id') or self.env.context.get('default_inbound_id')
        )
        if inbound:
            values.setdefault('inbound_id', inbound.id)
            values.setdefault('instance_id', inbound.instance_id.id)
            values.setdefault('user_id', inbound.user_id.id)
            values.setdefault('allowed_ips', inbound.allowed_ips)
            values.setdefault('active', inbound.active)
        return values

    def action_confirm(self):
        self.ensure_one()
        confirm_password(self.env, self.password)
        self.password = False
        self.inbound_id.with_context(s2s_password_confirmed=True).write({
            'instance_id': self.instance_id.id,
            'user_id': self.user_id.id,
            'allowed_ips': self.allowed_ips or False,
            'active': self.active,
        })
        return {'type': 'ir.actions.act_window_close'}
