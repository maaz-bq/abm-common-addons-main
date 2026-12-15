# -*- coding: utf-8 -*-
"""Minimal HS256 JWT (stdlib only). Same algorithm as zi_team on Odoo 18."""

import base64
import hashlib
import hmac
import json
import time


def _b64url_encode(raw):
    if isinstance(raw, str):
        raw = raw.encode('utf-8')
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _b64url_decode(text):
    pad = '=' * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode('ascii'))


def encode_hs256(payload, secret):
    header = {'alg': 'HS256', 'typ': 'JWT'}
    header_b64 = _b64url_encode(json.dumps(header, separators=(',', ':')))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(',', ':')))
    signing_input = ('%s.%s' % (header_b64, payload_b64)).encode('ascii')
    secret_bytes = secret.encode('utf-8') if isinstance(secret, str) else secret
    sig = hmac.new(secret_bytes, signing_input, hashlib.sha256).digest()
    return '%s.%s.%s' % (header_b64, payload_b64, _b64url_encode(sig))


def decode_hs256(token, secret, audience=None, issuer='hrms', leeway=120):
    """Return payload dict or raise ValueError."""
    if not token or token.count('.') != 2:
        raise ValueError('Malformed token')
    header_b64, payload_b64, sig_b64 = token.split('.')
    signing_input = ('%s.%s' % (header_b64, payload_b64)).encode('ascii')
    secret_bytes = secret.encode('utf-8') if isinstance(secret, str) else secret
    expected = hmac.new(secret_bytes, signing_input, hashlib.sha256).digest()
    try:
        given = _b64url_decode(sig_b64)
    except (TypeError, ValueError):
        raise ValueError('Malformed signature')
    if len(expected) != len(given) or not hmac.compare_digest(expected, given):
        raise ValueError('Invalid signature')
    try:
        payload = json.loads(_b64url_decode(payload_b64).decode('utf-8'))
    except (TypeError, ValueError):
        raise ValueError('Malformed payload')
    if issuer and payload.get('iss') != issuer:
        raise ValueError('Invalid issuer')
    if audience and payload.get('aud') != audience:
        raise ValueError('Invalid audience')
    now = int(time.time())
    exp = payload.get('exp')
    if exp is None:
        raise ValueError('Missing expiry')
    if int(exp) < now - int(leeway):
        raise ValueError('Token expired')
    iat = payload.get('iat')
    if iat is not None and int(iat) > now + int(leeway):
        raise ValueError('Token not yet valid')
    return payload
