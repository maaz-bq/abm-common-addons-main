# -*- coding: utf-8 -*-
from odoo import _, api, models
from odoo.exceptions import UserError

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerError

CHUNK_SIZE = 200
SYNC_PATH = '/warranty/sync'
SYNC_TIMEOUT = 120
HRMS_PEER_CODE = 'HRMS'


class WarrantySyncTransport(models.AbstractModel):
    _name = 'warranty.sync.transport'
    _description = 'Warranty S2S transport to HRMS'

    @api.model
    def push_events(self, events, timeout=SYNC_TIMEOUT):
        """Send events to HRMS in chunks. Returns merged {'results': [...]}."""
        if not events:
            return {'results': []}
        if not isinstance(events, list):
            raise UserError(_('Warranty events must be a list.'))
        bridge = self.env['s2s.bridge']
        merged = []
        for start in range(0, len(events), CHUNK_SIZE):
            chunk = events[start:start + CHUNK_SIZE]
            try:
                result = bridge.call(
                    HRMS_PEER_CODE,
                    SYNC_PATH,
                    {'events': chunk},
                    timeout=timeout,
                )
            except S2SPeerError as exc:
                message = exc.args[0] if exc.args else str(exc)
                if not isinstance(message, str):
                    message = str(message)
                raise S2SPeerError(message) from None
            if not isinstance(result, dict):
                raise UserError(_('HRMS returned an unexpected warranty sync result.'))
            chunk_results = result.get('results')
            if chunk_results is None:
                raise UserError(_('HRMS warranty sync result is missing results.'))
            if not isinstance(chunk_results, list):
                raise UserError(_('HRMS warranty sync results must be a list.'))
            if len(chunk_results) != len(chunk):
                raise UserError(_(
                    'HRMS returned %(got)s warranty results for %(sent)s events.'
                ) % {'got': len(chunk_results), 'sent': len(chunk)})
            merged.extend(chunk_results)
        return {'results': merged}
