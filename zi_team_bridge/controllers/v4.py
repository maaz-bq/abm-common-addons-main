# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_ok


class TeamV4Controller(http.Controller, TeamV4ApiMixin):

    @http.route('/api/v4/ping', type='json', auth='none', methods=['POST'], csrf=False)
    def ping(self, **kw):
        icp = request.env['ir.config_parameter'].sudo()
        return json_ok([{
            'ok': True,
            'backend': icp.get_param('hrms_team_v4.backend_code') or '',
            'token_configured': bool(icp.get_param('hrms_team_v4.access_token')),
        }])

    @http.route('/api/v4/me', type='json', auth='none', methods=['POST'], csrf=False)
    def me(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/me')
        if err:
            return err
        company = env.user.company_id
        return json_ok([{
            'id': env.user.id,
            'name': env.user.name,
            'login': env.user.login,
            'company_id': company.id,
            'company_name': company.name,
            'aud': claims.get('aud'),
            'user_id': claims.get('user_id'),
        }])
