# -*- coding: utf-8 -*-
from odoo.http import request

from odoo.addons.zi_team_bridge.models.hrms_team_v4_auth import TeamV4AuthError
from odoo.addons.zi_team_bridge.utils.dhaka import (
    DHAKA_TZ,
    dhaka_today,
    dhaka_today_utc_bounds,
)


def json_ok(response, message='Success', status=200):
    return {
        'status': status,
        'message': message,
        'response': response,
    }


def json_err(status, message, response=None):
    return {
        'status': status,
        'message': message,
        'response': response if response is not None else [message],
    }


class TeamV4ApiMixin(object):
    """Bearer S2S access token + body user_id → env.with_user(user_id)."""

    def _auth(self, kw, route):
        """Return (env, claims, error_dict). error_dict is set on failure."""
        claims = {}
        try:
            claims, user = request.env['hrms.team.v4.auth'].sudo().verify(
                request.httprequest, kw)
        except TeamV4AuthError as err:
            return None, claims, json_err(err.status, str(err))
        return request.env(user=user.id), claims, None

    def _need_model(self, env, model):
        if model not in env:
            return json_err(501, 'Not available on this ERP: %s' % model)
        return None

    def _employee(self, env):
        if 'hr.employee' not in env:
            return env['hr.employee']
        return env['hr.employee'].search([('user_id', '=', env.user.id)], limit=1)

    def _dhaka_today(self):
        return dhaka_today()

    def _dhaka_today_utc_bounds(self):
        return dhaka_today_utc_bounds()

    def _dhaka_tz_name(self):
        return DHAKA_TZ

    def _exc_message(self, exc):
        text = str(exc)
        return text.split(',')[0].strip("('") or text
