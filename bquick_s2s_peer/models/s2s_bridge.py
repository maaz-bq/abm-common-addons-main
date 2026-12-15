# -*- coding: utf-8 -*-
import hmac
import json

import requests

from odoo import _, api, models
from odoo.exceptions import UserError

from .s2s_errors import S2SPeerAuthError, S2SPeerError
from .s2s_http import (
    REQUEST_CONTENT_TYPE,
    check_domain,
    join_url,
    normalize_code,
    public_detail,
)

DEFAULT_TIMEOUT = 60


class S2SBridge(models.AbstractModel):
    _name = 's2s.bridge'
    _description = 'S2S Peer client and server'

    @api.model
    def _domain_message(self, problem):
        if problem == 'credentials':
            return _('Instance domain must not include a username or password.')
        if problem == 'query':
            return _('Instance domain must not include a query or fragment.')
        if problem:
            return _('Instance domain must be http or https.')
        return None

    @api.model
    def _own_instance_code(self, required=True):
        instance = self.env['s2s.instance'].sudo().with_context(
            active_test=True,
        ).search([('is_this_database', '=', True)], limit=1)
        code = instance.code if instance else False
        if not code and required:
            raise UserError(_(
                'Mark one active S2S instance as this database under '
                'Settings → S2S Peer → Instances before calling a peer.'
            ))
        return code or ''

    @api.model
    def call(self, peer, path, payload=None, timeout=DEFAULT_TIMEOUT):
        """POST a JSON envelope to a peer. Returns the envelope result."""
        code = normalize_code(peer)
        if not code:
            raise UserError(_('Instance code is required.'))
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise UserError(_('Peer payload must be a JSON object.'))
        path = (path or '').strip()
        if not path or '://' in path or path.startswith('//'):
            raise UserError(_('Pass an API path on the peer, not a full URL.'))

        caller = self._own_instance_code(required=True)
        outbound = self.env['s2s.outbound'].sudo().with_context(
            active_test=True,
        ).search([('instance_code', '=', code)], limit=1)
        if not outbound:
            raise UserError(_('No outbound peer %(peer)s is configured.') % {'peer': code})
        token = (outbound.token or '').strip()
        if not token:
            raise UserError(_('Outbound peer %(peer)s has no Bearer token.') % {'peer': code})
        domain = (outbound.domain or '').strip()
        message = self._domain_message(check_domain(domain))
        if message:
            raise UserError(message)
        url = join_url(domain, path)

        body = json.dumps({
            'caller': caller,
            'payload': payload,
        })
        headers = {
            'Authorization': 'Bearer %s' % token,
            'Content-Type': REQUEST_CONTENT_TYPE,
            'Accept': 'application/json',
        }
        try:
            response = requests.post(
                url,
                data=body.encode('utf-8'),
                headers=headers,
                timeout=timeout,
                allow_redirects=False,
                verify=True,
            )
        except requests.RequestException as exc:
            raise S2SPeerError(self._transport_error_message(code, url, exc))
        return self._read_peer_response(response, code, token)

    @api.model
    def _transport_error_message(self, peer, url, exc):
        """User-facing text for network failures (no stack / urllib dump)."""
        if isinstance(exc, requests.Timeout):
            return _(
                'Peer %(peer)s timed out at %(url)s. '
                'Check that the company ERP is running and try again.'
            ) % {'peer': peer, 'url': url}
        if isinstance(exc, requests.ConnectionError):
            return _(
                'Could not reach peer %(peer)s at %(url)s. '
                'Start the company ERP (or fix the S2S instance Domain) and try again.'
            ) % {'peer': peer, 'url': url}
        detail = public_detail('%s' % exc, '') or exc.__class__.__name__
        if 'Connection refused' in detail or 'Failed to establish' in detail:
            return _(
                'Could not reach peer %(peer)s at %(url)s. '
                'Start the company ERP (or fix the S2S instance Domain) and try again.'
            ) % {'peer': peer, 'url': url}
        if len(detail) > 160:
            detail = detail[:157] + '...'
        return _('Call to peer %(peer)s failed: %(detail)s') % {
            'peer': peer,
            'detail': detail,
        }

    @api.model
    def _read_peer_response(self, response, peer, token):
        status = getattr(response, 'status_code', 0)
        try:
            body = response.json()
        except ValueError:
            raise S2SPeerError(self._public_error(
                peer, status, _('non-JSON response'), token,
            ))
        if not isinstance(body, dict) or 'ok' not in body:
            raise S2SPeerError(self._public_error(
                peer, status, _('response is missing the JSON envelope'), token,
            ))
        if status >= 400 or not body.get('ok'):
            error = body.get('error') or _('request failed')
            if not isinstance(error, str):
                error = _('request failed')
            raise S2SPeerError(self._public_error(peer, status, error, token))
        if 'result' not in body or body.get('result') is None:
            return {}
        return body['result']

    @api.model
    def _public_error(self, peer, status, error, token):
        detail = public_detail(error, token) or _('request failed')
        return _('%(peer)s: %(detail)s') % {
            'peer': peer,
            'detail': detail,
        }

    @api.model
    def accept(self, httprequest):
        """Authenticate an inbound call. Returns ``(trust, payload, env)``."""
        token = self._extract_token(httprequest)
        if not token:
            raise S2SPeerAuthError(_('Missing Bearer token'), status=401)
        trust = self._match_trust(token, httprequest)
        body = self._read_request_json(httprequest)
        caller = body.get('caller')
        if not isinstance(caller, str) or normalize_code(caller) != trust.instance_code:
            raise S2SPeerAuthError(_('Caller does not match the token'), status=403)
        if 'payload' not in body:
            payload = {}
        else:
            payload = body.get('payload')
        if not isinstance(payload, dict):
            raise S2SPeerAuthError(_('Payload must be a JSON object'), status=400)
        user = trust.user_id
        if not user or not user.active:
            raise S2SPeerAuthError(
                _('Technical user is missing or archived'),
                status=500,
            )
        env = self.env(user=user.id)
        trust = env['s2s.inbound'].sudo().browse(trust.id)
        return trust, payload, env

    @api.model
    def _extract_token(self, httprequest):
        headers = getattr(httprequest, 'headers', {}) or {}
        auth = headers.get('Authorization') or headers.get('authorization') or ''
        if not isinstance(auth, str):
            auth = ''
        if auth.lower().startswith('bearer '):
            return auth.split(' ', 1)[1].strip()
        return ''

    @api.model
    def _match_trust(self, token, httprequest):
        inbound = self.env['s2s.inbound'].sudo().with_context(active_test=True)
        trusts = inbound.search([])
        matched = inbound.browse()
        for trust in trusts:
            stored = trust.token or ''
            if not stored:
                continue
            try:
                same = hmac.compare_digest(stored, token)
            except (TypeError, ValueError):
                same = False
            if same:
                matched |= trust
        if len(matched) != 1:
            raise S2SPeerAuthError(_('Invalid access token'), status=401)
        trust = matched[0]
        self._check_ip(trust, httprequest)
        return trust

    @api.model
    def _check_ip(self, trust, httprequest):
        allowed = []
        raw = trust.allowed_ips or ''
        for chunk in raw.replace(';', ',').split(','):
            item = chunk.strip()
            if item:
                allowed.append(item)
        if not allowed:
            return
        remote = (getattr(httprequest, 'remote_addr', None) or '').strip()
        if remote not in allowed:
            raise S2SPeerAuthError(_('Caller address is not allowed'), status=403)

    @api.model
    def _read_request_json(self, httprequest):
        try:
            raw = httprequest.get_data(as_text=True)
        except TypeError:
            raw = httprequest.get_data()
        if isinstance(raw, bytes):
            raw = raw.decode('utf-8')
        raw = (raw or '').strip()
        if not raw:
            return {}
        try:
            body = json.loads(raw)
        except ValueError:
            raise S2SPeerAuthError(_('Invalid JSON'), status=400)
        if not isinstance(body, dict):
            raise S2SPeerAuthError(_('JSON body must be an object'), status=400)
        return body
