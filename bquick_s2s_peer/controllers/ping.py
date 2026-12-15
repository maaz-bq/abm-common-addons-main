# -*- coding: utf-8 -*-
import json
import logging

from odoo import http
from odoo.http import request

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerAuthError

_logger = logging.getLogger(__name__)


class S2SPeerPing(http.Controller):

    @http.route(
        '/s2s_peer/ping',
        type='http',
        auth='none',
        methods=['POST'],
        csrf=False,
    )
    def ping(self, **kwargs):
        try:
            trust, _payload, env = request.env['s2s.bridge'].accept(
                request.httprequest,
            )
        except S2SPeerAuthError as exc:
            return self._respond({'ok': False, 'error': str(exc)}, exc.status)
        except Exception as exc:
            _logger.warning(
                'S2S peer ping failed (%s)', exc.__class__.__name__,
            )
            return self._respond(
                {'ok': False, 'error': 'S2S peer request failed'},
                500,
            )
        own = request.env['s2s.bridge']._own_instance_code(required=False)
        return self._respond({
            'ok': True,
            'result': {
                'caller': trust.instance_code,
                'peer': own,
                'uid': env.uid,
            },
        })

    def _respond(self, payload, status=200):
        response = request.make_response(
            json.dumps(payload),
            headers=[('Content-Type', 'application/json')],
        )
        response.status_code = status
        return response
