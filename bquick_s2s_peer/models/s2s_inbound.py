# -*- coding: utf-8 -*-
import secrets

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class S2SInbound(models.Model):
    """A peer allowed to call this database. This side generates the token."""

    _name = 's2s.inbound'
    _description = 'S2S Inbound Peer'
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
        help='Instance of the database that calls this one.',
    )
    instance_code = fields.Char(related='instance_id.code', store=True, readonly=True)
    token = fields.Char(
        copy=False,
        groups='bquick_s2s_peer.group_s2s_peer_manager',
    )
    token_set = fields.Boolean(compute='_compute_token_set', string='Token set')
    token_generated_at = fields.Datetime(readonly=True, copy=False, tracking=True)
    token_generated_by = fields.Many2one(
        'res.users', readonly=True, copy=False, tracking=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='Technical user',
        required=True,
        ondelete='restrict',
        default=lambda self: self.env.ref(
            'bquick_s2s_peer.user_s2s_peer',
            raise_if_not_found=False,
        ),
        help='create_uid for records this trust creates.',
        tracking=True,
    )
    allowed_ips = fields.Char(
        string='Allowed addresses',
        tracking=True,
        help='Comma-separated remote addresses. Empty allows any address. '
             'Compared to the address Odoo sees, not X-Forwarded-For.',
    )
    active = fields.Boolean(default=True, tracking=True)

    _sql_constraints = [
        (
            'instance_unique',
            'unique(instance_id)',
            'Each instance can be registered once for inbound calls.',
        ),
    ]

    @api.depends('token')
    def _compute_token_set(self):
        for record in self:
            record.token_set = bool(record.sudo().token)

    @api.constrains('instance_id')
    def _check_instance_not_this_database(self):
        for record in self:
            if record.instance_id.is_this_database:
                raise ValidationError(_(
                    'Inbound peers cannot use the instance marked as this database.'
                ))

    def write(self, vals):
        if (
            not self.env.su
            and not self.env.context.get('s2s_password_confirmed')
        ):
            raise UserError(_(
                'Edit this inbound peer with the Edit button. '
                'Enter your password to confirm.'
            ))
        return self._write_hiding_token(vals)

    def unlink(self):
        raise UserError(_('An inbound peer cannot be deleted.'))

    def action_edit(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Edit inbound peer'),
            'res_model': 's2s.inbound.edit',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_inbound_id': self.id},
        }

    def toggle_active(self):
        raise UserError(_(
            'Archive or unarchive this inbound peer with the Edit button. '
            'Enter your password to confirm.'
        ))

    def action_regenerate_token(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Regenerate token'),
            'res_model': 's2s.token.regenerate',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_inbound_id': self.id},
        }

    def _issue_token(self):
        self.ensure_one()
        if not self.env.context.get('s2s_password_confirmed'):
            raise UserError(_(
                'Regenerate the token from the confirmation dialog.'
            ))
        token = secrets.token_urlsafe(48)
        self.write({
            'token': token,
            'token_generated_at': fields.Datetime.now(),
            'token_generated_by': self.env.uid,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Copy the new peer token'),
            'res_model': 's2s.token.reveal',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_token': token,
                'default_inbound_id': self.id,
            },
        }
