# -*- coding: utf-8 -*-
import hmac
import secrets

from odoo import models


class TeamV4AuthError(Exception):

    def __init__(self, message, status=401):
        super(TeamV4AuthError, self).__init__(message)
        self.status = status


class HrmsTeamV4Auth(models.AbstractModel):
    _name = 'hrms.team.v4.auth'
    _description = 'ZI Team Bridge S2S access-token verification'

    def extract_token(self, httprequest, params):
        auth = httprequest.headers.get('Authorization') or ''
        if auth.lower().startswith('bearer '):
            return auth.split(' ', 1)[1].strip()
        params = params or {}
        return (params.get('token') or params.get('access_token') or '').strip()

    def _configured_access_token(self):
        return (self.env['ir.config_parameter'].sudo().get_param(
            'hrms_team_v4.access_token') or '').strip()

    def _backend_code(self):
        return (self.env['ir.config_parameter'].sudo().get_param(
            'hrms_team_v4.backend_code') or '').strip().lower()

    def regenerate_access_token(self):
        """Create a new long-lived token; previous token stops working immediately."""
        token = secrets.token_urlsafe(48)
        self.env['ir.config_parameter'].sudo().set_param(
            'hrms_team_v4.access_token', token)
        return token

    def _resolve_user_id(self, params):
        """ERP user to act as. Prefer user_id; act_as accepted as alias."""
        params = params or {}
        raw = params.get('user_id')
        if raw in (None, False, ''):
            raw = params.get('act_as')
        if raw in (None, False, ''):
            raise TeamV4AuthError('Missing user_id (ERP res.users id to act as)')
        try:
            return int(raw)
        except (TypeError, ValueError):
            raise TeamV4AuthError('Invalid user_id')

    def verify(self, httprequest, params=None):
        """Return (claims, res.users). Raises TeamV4AuthError.

        Auth is server-to-server: Bearer long-lived access token + body user_id.
        The token does not expire until regenerated. Requests run as with_user(user_id).
        """
        code = self._backend_code()
        expected = self._configured_access_token()
        if not code or not expected:
            raise TeamV4AuthError(
                'ZI Team Bridge is not configured on this ERP '
                '(set instance code and generate access token).',
                status=500,
            )
        token = self.extract_token(httprequest, params)
        if not token:
            raise TeamV4AuthError('Missing Bearer token')
        if not hmac.compare_digest(token, expected):
            raise TeamV4AuthError('Invalid access token')

        user_id = self._resolve_user_id(params)
        user = self.env['res.users'].sudo().browse(user_id)
        if not user.exists() or not user.active:
            raise TeamV4AuthError('ERP user is missing or archived')

        claims = {
            'aud': code,
            'user_id': user.id,
            'act_as': user.id,
            'auth': 'access_token',
        }
        return claims, user
