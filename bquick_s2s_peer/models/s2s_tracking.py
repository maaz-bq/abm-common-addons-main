# -*- coding: utf-8 -*-
from odoo import _, models


class S2STracked(models.AbstractModel):
    """Chatter for S2S records. Token values are never tracked."""

    _name = 's2s.tracked'
    _description = 'S2S Peer tracked record'
    _inherit = ['mail.thread']

    def _post_token_replaced(self):
        body = _('Bearer token replaced.')
        for record in self:
            record._message_log(body=body)

    def _write_hiding_token(self, vals):
        vals = dict(vals)
        token_changed = 'token' in vals
        token = vals.pop('token') if token_changed else None
        result = True
        if vals:
            result = super(S2STracked, self).write(vals)
        if token_changed:
            super(S2STracked, self.with_context(mail_notrack=True)).write({
                'token': token,
            })
            self._post_token_replaced()
        return result

    def _get_tracked_fields(self, *args, **kwargs):
        tracked = dict(super(S2STracked, self)._get_tracked_fields(*args, **kwargs))
        tracked.pop('token', None)
        tracked.pop('token_input', None)
        return tracked

    def _track_get_fields(self):
        tracked = set(super(S2STracked, self)._track_get_fields())
        tracked.discard('token')
        tracked.discard('token_input')
        return tracked
