# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class S2SOutbound(models.Model):
    """A peer this database calls. Domain comes from the instance."""

    _name = 's2s.outbound'
    _description = 'S2S Outbound Peer'
    _inherit = ['s2s.tracked']
    _rec_name = 'instance_id'
    _order = 'instance_id'

    instance_id = fields.Many2one(
        's2s.instance',
        string='Instance',
        required=True,
        ondelete='restrict',
        tracking=True,
        domain=[('is_this_database', '=', False)],
    )
    domain = fields.Char(related='instance_id.domain', readonly=True)
    instance_code = fields.Char(related='instance_id.code', store=True, readonly=True)
    token = fields.Char(
        copy=False,
        groups='bquick_s2s_peer.group_s2s_peer_manager',
        help='Bearer token generated on the peer. Never logged.',
    )
    token_input = fields.Char(
        string='Bearer token',
        store=False,
        groups='bquick_s2s_peer.group_s2s_peer_manager',
        help='Paste the token from the peer. Leave empty when editing to keep the current token.',
    )
    token_set = fields.Boolean(compute='_compute_token_set', string='Token set')
    active = fields.Boolean(default=True, tracking=True)

    _sql_constraints = [
        (
            'instance_unique',
            'unique(instance_id)',
            'Each instance can be registered once for outbound calls.',
        ),
    ]

    @api.depends('token')
    def _compute_token_set(self):
        for record in self:
            record.token_set = bool(record.sudo().token)

    @api.model_create_multi
    def create(self, vals_list):
        prepared = [self._prepare_create_vals(vals) for vals in vals_list]
        return super(S2SOutbound, self).create(prepared)

    def _prepare_create_vals(self, vals):
        vals = dict(vals)
        raw = (vals.pop('token_input', None) or '').strip()
        if raw:
            vals['token'] = raw
        token = (vals.get('token') or '').strip()
        if not token:
            raise ValidationError(_('Set the Bearer token for this peer.'))
        vals['token'] = token
        return vals

    @api.constrains('instance_id')
    def _check_instance_not_this_database(self):
        for record in self:
            if record.instance_id.is_this_database:
                raise ValidationError(_(
                    'Outbound peers cannot use the instance marked as this database.'
                ))

    def write(self, vals):
        vals = dict(vals)
        if 'token_input' in vals:
            raw = (vals.pop('token_input') or '').strip()
            if raw:
                vals['token'] = raw
        if not vals:
            return True
        if (
            not self.env.su
            and not self.env.context.get('s2s_password_confirmed')
        ):
            raise UserError(_(
                'Edit this outbound peer with the Edit button. '
                'Enter your password to confirm.'
            ))
        return self._write_hiding_token(vals)

    def unlink(self):
        raise UserError(_('An outbound peer cannot be deleted.'))

    def action_edit(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Edit outbound peer'),
            'res_model': 's2s.outbound.edit',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_outbound_id': self.id},
        }

    def toggle_active(self):
        raise UserError(_(
            'Archive or unarchive this outbound peer with the Edit button. '
            'Enter your password to confirm.'
        ))

    def action_ping(self):
        self.ensure_one()
        result = self.env['s2s.bridge'].call(
            self.instance_id.code, '/s2s_peer/ping', {},
        )
        peer = ''
        uid = ''
        if isinstance(result, dict):
            # ping returns caller (= who we are) and peer (= who answered)
            peer = result.get('peer') or ''
            uid = result.get('uid') if result.get('uid') is not None else ''
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Peer answered'),
                'message': _('Peer %s answered (uid %s).') % (
                    peer or self.instance_id.code, uid,
                ),
                'type': 'success',
                'sticky': False,
            },
        }
