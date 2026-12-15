# -*- coding: utf-8 -*-
import json
import logging

from odoo import http
from odoo.exceptions import except_orm
from odoo.http import request

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerAuthError
from odoo.addons.bquick_s2s_peer.models.s2s_http import user_error_text

_logger = logging.getLogger(__name__)


class ZiSalaryJournalController(http.Controller):

    @http.route(
        '/zi/salary_journal',
        type='http',
        auth='none',
        methods=['POST'],
        csrf=False,
    )
    def salary_journal(self, **kwargs):
        try:
            _trust, payload, env = request.env['s2s.bridge'].accept(
                request.httprequest,
            )
            result = env['zi.salary.journal.receive'].apply(payload)
        except S2SPeerAuthError as exc:
            return self._respond({'ok': False, 'error': str(exc)}, exc.status)
        except except_orm as exc:
            # UserError and ValidationError. Status 400 keeps the message
            # as JSON. A 500 from this route was coming back as an HTML page,
            # which HRMS could only describe as a non-JSON response.
            return self._respond({'ok': False, 'error': user_error_text(exc)}, 400)
        except Exception:
            _logger.exception('ZI salary journal receive failed')
            return self._respond(
                {
                    'ok': False,
                    'error': (
                        'WBL could not save this journal entry. '
                        'Ask the person who looks after WBL to check it, '
                        'then send the failed journal entries again.'
                    ),
                },
                400,
            )
        return self._respond({'ok': True, 'result': result})

    def _respond(self, payload, status=200):
        response = request.make_response(
            json.dumps(payload),
            headers=[('Content-Type', 'application/json')],
        )
        response.status_code = status
        return response
