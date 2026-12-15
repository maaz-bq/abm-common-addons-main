# -*- coding: utf-8 -*-
import json
import logging

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerAuthError

_logger = logging.getLogger(__name__)


class ZiEmployeeSyncController(http.Controller):

    @http.route(
        '/zi/employee_sync',
        type='http',
        auth='none',
        methods=['POST'],
        csrf=False,
    )
    def sync(self, **kwargs):
        try:
            _trust, payload, env = request.env['s2s.bridge'].accept(
                request.httprequest,
            )
            employees = payload.get('employees') if isinstance(payload, dict) else None
            result = env['zi.employee.sync.receive'].apply(employees)
        except S2SPeerAuthError as exc:
            return self._respond({'ok': False, 'error': str(exc)}, exc.status)
        except UserError as exc:
            # The message is a fixed validation string, not the request body.
            return self._respond({'ok': False, 'error': str(exc)}, 400)
        except Exception as exc:
            _logger.warning(
                'ZI employee sync failed (%s)', exc.__class__.__name__,
            )
            return self._respond(
                {'ok': False, 'error': 'Employee sync failed'},
                500,
            )
        return self._respond({'ok': True, 'result': result})

    def _respond(self, payload, status=200):
        response = request.make_response(
            json.dumps(payload),
            headers=[('Content-Type', 'application/json')],
        )
        response.status_code = status
        return response
