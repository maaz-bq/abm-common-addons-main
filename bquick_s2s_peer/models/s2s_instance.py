# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .s2s_http import check_domain, normalize_code


class S2SInstance(models.Model):
    _name = 's2s.instance'
    _description = 'S2S Instance'
    _inherit = ['mail.thread']
    _order = 'code'
    _rec_name = 'name'

    name = fields.Char(required=True, tracking=True)
    code = fields.Char(
        required=True,
        tracking=True,
        help='Short code used in API envelopes (for example HRMS or WBL).',
    )
    domain = fields.Char(
        required=True,
        string='Domain',
        tracking=True,
        help='http or https origin used as the outbound base URL for this instance. '
             'No path, user, password, query, or fragment.',
    )
    is_this_database = fields.Boolean(
        string='This database',
        default=False,
        tracking=True,
        help='Exactly one active instance may be marked as this database. '
             'Its code is sent as caller on every outbound call.',
    )
    active = fields.Boolean(default=True, tracking=True)

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Each instance code must be unique.'),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for vals in vals_list:
            vals = dict(vals)
            vals['code'] = normalize_code(vals.get('code'))
            if vals.get('domain'):
                vals['domain'] = vals['domain'].strip()
            prepared.append(vals)
        records = super(S2SInstance, self).create(prepared)
        marked = records.filtered('is_this_database')
        if marked:
            marked[-1]._clear_other_this_database()
        return records

    def write(self, vals):
        vals = dict(vals)
        if 'code' in vals:
            vals['code'] = normalize_code(vals.get('code'))
        if vals.get('domain'):
            vals['domain'] = vals['domain'].strip()
        archiving = 'active' in vals and not vals['active']
        if archiving:
            for record in self:
                blockers = record._usage_blockers()
                if blockers:
                    raise UserError(_(
                        'Instance %(name)s cannot be archived while it is set on a '
                        'company or used by an active outbound or inbound peer.\n%(detail)s'
                    ) % {
                        'name': record.display_name,
                        'detail': blockers,
                    })
            vals['is_this_database'] = False
        result = super(S2SInstance, self).write(vals)
        if vals.get('is_this_database'):
            self._clear_other_this_database()
        return result

    def unlink(self):
        raise UserError(_('An S2S instance cannot be deleted.'))

    def toggle_active(self):
        for record in self:
            record.write({'active': not record.active})
        return True

    def _clear_other_this_database(self):
        others = self.env['s2s.instance'].with_context(active_test=False).search([
            ('is_this_database', '=', True),
            ('id', 'not in', self.ids),
        ])
        if others:
            others.with_context(s2s_skip_this_db_check=True).write({
                'is_this_database': False,
            })

    @api.constrains('domain')
    def _check_domain(self):
        bridge = self.env['s2s.bridge']
        for record in self:
            message = bridge._domain_message(check_domain(record.domain))
            if message:
                raise ValidationError(message)

    @api.constrains('code')
    def _check_code(self):
        for record in self:
            if not record.code:
                raise ValidationError(_('Instance code is required.'))

    @api.constrains('is_this_database', 'active')
    def _check_this_database(self):
        if self.env.context.get('s2s_skip_this_db_check'):
            return
        marked = self.env['s2s.instance'].with_context(active_test=True).search([
            ('is_this_database', '=', True),
        ])
        if len(marked) > 1:
            raise ValidationError(_(
                'Only one active instance can be marked as this database.'
            ))

    def _usage_blockers(self):
        self.ensure_one()
        parts = []
        companies = self.env['res.company'].sudo().search([
            ('s2s_instance_id', '=', self.id),
        ])
        if companies:
            parts.append(_('Companies: %s') % ', '.join(companies.mapped('name')))
        outbound = self.env['s2s.outbound'].sudo().search([
            ('instance_id', '=', self.id),
            ('active', '=', True),
        ])
        if outbound:
            parts.append(_('Active outbound peers: %s') % ', '.join(
                outbound.mapped('instance_id.code')
            ))
        inbound = self.env['s2s.inbound'].sudo().search([
            ('instance_id', '=', self.id),
            ('active', '=', True),
        ])
        if inbound:
            parts.append(_('Active inbound peers: %s') % ', '.join(
                inbound.mapped('instance_id.code')
            ))
        return '\n'.join(parts)
