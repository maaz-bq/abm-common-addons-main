# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import base64
import decimal
import hashlib
import hmac
import json
import os
import re
import struct
import time

MAX_BODY_BYTES = 100 * 1024
# VAT API server defaults (GET /api/limits); Odoo caps batches to these in vat.api.config.
API_MAX_ROWS = 1000
API_MAX_BODY_BYTES = 1_000_000
TOTP_DIGITS = 6
TOTP_STEP = 30

TARGET_MODELS = [
    ('branch', 'Branch'),
    ('customer', 'Customer'),
    ('supplier', 'Supplier'),
    ('product', 'Product'),
    ('unit', 'Unit'),
    ('sale', 'Sale'),
    ('credit_note', 'Credit Note'),
    ('purchase', 'Purchase'),
    ('opening_stock', 'Opening Stock'),
    ('raw_material', 'Raw Material'),
    ('wastage', 'Wastage'),
]

KEY_PARTS = {
    'branch': ('BRANCH_CODE',),
    'customer': ('CUSTOMERCODE',),
    'supplier': ('SUPPLIER_CODE',),
    'product': ('PRODUCT_CODE',),
    'unit': ('UNITCODE',),
    'sale': ('ORDERNO', 'PRODUCT_CODE'),
    'credit_note': ('NOTE_NO', 'ITEM_CODE'),
    'purchase': ('CHALLAN_BENO', 'ITEM_CODE'),
    'opening_stock': ('OPENINGINFOID', 'COMPANYINFOID', 'OPENING_TYPE'),
    'raw_material': ('MATERIAL_CODE',),
    'wastage': ('WASTAGE_GRNNO', 'ITEM_CODE'),
}

CODE_FIELDS = {target: parts[0] for target, parts in KEY_PARTS.items()}


def totp_secret_from_env():
    """Return TOTP_SECRET from the process environment, or an empty string."""
    return (os.environ.get('TOTP_SECRET') or '').strip()


def generate_totp(secret, for_time=None, digits=TOTP_DIGITS, step=TOTP_STEP):
    """6-digit TOTP (SHA-1, 30s) compatible with otplib authenticator.generate."""
    normalized = secret.strip().replace(' ', '').upper()
    padding = '=' * ((8 - (len(normalized) % 8)) % 8)
    key = base64.b32decode(normalized + padding)
    moment = time.time() if for_time is None else for_time
    counter = int(moment) // step
    digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0f
    binary = struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7fffffff
    return str(binary % (10 ** digits)).zfill(digits)


def dumps_rows(rows):
    return json.dumps(rows, default=str)


HASH_ALGORITHM = 'vat-jcs-sha256-v1'
# Transport-only keys never part of the payload hash (DEC-072).
SYNC_TRANSPORT_KEYS = frozenset(['sync_operation_id', 'SYNC_OPERATION_ID'])


def _jcs_number(value):
    """Serialize a number like ECMAScript Number.prototype.toString (RFC 8785 section 3.2.2.3)."""
    if isinstance(value, int):
        return str(value)
    if value != value or value in (float('inf'), float('-inf')):
        raise ValueError('NaN and Infinity cannot be canonicalized.')
    if value == 0:
        return '0'
    sign, digits, exponent = decimal.Decimal(repr(float(value))).as_tuple()
    digits = list(digits)
    while len(digits) > 1 and digits[-1] == 0:
        digits.pop()
        exponent += 1
    text = ''.join(str(digit) for digit in digits)
    count = len(text)
    point = count + exponent
    prefix = '-' if sign else ''
    if count <= point <= 21:
        return prefix + text + '0' * (point - count)
    if 0 < point <= 21:
        return prefix + text[:point] + '.' + text[point:]
    if -6 < point <= 0:
        return prefix + '0.' + '0' * (-point) + text
    power = point - 1
    mantissa = text[0] if count == 1 else '%s.%s' % (text[0], text[1:])
    return '%s%se%s%d' % (prefix, mantissa, '+' if power >= 0 else '-', abs(power))


def jcs_dumps(value):
    """RFC 8785 JSON Canonicalization Scheme text for JSON-compatible Python values."""
    if value is None:
        return 'null'
    if value is True:
        return 'true'
    if value is False:
        return 'false'
    if isinstance(value, (int, float)):
        return _jcs_number(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return '[%s]' % ','.join(jcs_dumps(item) for item in value)
    if isinstance(value, dict):
        keys = sorted(value, key=lambda key: key.encode('utf-16-be', 'surrogatepass'))
        return '{%s}' % ','.join(
            '%s:%s' % (json.dumps(key, ensure_ascii=False), jcs_dumps(value[key])) for key in keys
        )
    raise TypeError('Cannot canonicalize %s.' % type(value).__name__)


def product_vat_code(product):
    """``product.product.product_code`` for MSSQL nvarchar product / item keys."""
    if not product:
        return ''
    code = getattr(product, 'product_code', None)
    if not code or code == '/':
        return ''
    return str(code).strip()


def unit_identifier_value(uom):
    """DEC-075: ``uom.unique_identifier`` as int for MSSQL UNITID / MAT_UNITID, or None."""
    if not uom:
        return None
    identifier = uom.env['uom.uom']._parse_numeric_unique_identifier(uom.unique_identifier)
    if not identifier:
        return None
    return int(identifier)


def normalize_sync_row(row):
    """Row exactly as auto-sync POSTs and hashes it (DEC-072 / DEC-081).

    Drops transport keys, None and empty or blank strings. Numeric zero is kept.
    """
    normalized = {}
    for key, value in row.items():
        if key in SYNC_TRANSPORT_KEYS or value is None:
            continue
        if isinstance(value, str):
            if not value.strip():
                continue
        normalized[key] = value
    return normalized


def payload_hash(row):
    """Lowercase hex SHA-256 of the JCS form of the normalized row (`vat-jcs-sha256-v1`)."""
    canonical = jcs_dumps(normalize_sync_row(row))
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def body_size(rows):
    return len(dumps_rows(rows).encode('utf-8'))


def split_rows(rows, batch_size, max_bytes=MAX_BODY_BYTES):
    """Split rows so each JSON array stays within count and byte limits.

    An oversize single row is returned as {'rows': [row], 'oversize': True}.
    """
    limit = batch_size if batch_size and batch_size > 0 else 100
    batches = []
    current = []
    for row in rows:
        if body_size([row]) > max_bytes:
            if current:
                batches.append({'rows': current, 'oversize': False})
                current = []
            batches.append({'rows': [row], 'oversize': True})
            continue
        trial = current + [row]
        over_count = len(trial) > limit
        over_bytes = body_size(trial) > max_bytes
        if current and (over_count or over_bytes):
            batches.append({'rows': current, 'oversize': False})
            current = [row]
        else:
            current = trial
    if current:
        batches.append({'rows': current, 'oversize': False})
    return batches


def row_key(target_model, row):
    """Case-insensitive key. Composite keys join parts with '|'. Empty if any part is missing."""
    parts = KEY_PARTS.get(target_model) or ()
    normalized = []
    for name in parts:
        text = '' if row.get(name) is None else str(row.get(name)).strip().upper()
        if not text:
            return ''
        normalized.append(text)
    return '|'.join(normalized)


def retry_after_seconds(payload, status_code):
    """Seconds to wait. 429 defaults to 60, 503 to 10. Capped at 60."""
    default = 60 if status_code == 429 else 10
    raw = default
    if isinstance(payload, dict) and payload.get('retryAfter') not in (None, ''):
        raw = payload.get('retryAfter')
    try:
        seconds = int(raw)
    except (TypeError, ValueError):
        seconds = default
    if seconds < 0:
        seconds = default
    return min(seconds, 60)


def response_payload(response):
    try:
        payload = response.json()
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def conflict_codes_from_message(message):
    """Pull codes out of a 409 message such as 'Customer code already exists: C001'."""
    if not message or ':' not in message:
        return []
    tail = message.split(':', 1)[1]
    return [part.strip() for part in re.split(r'[,;]+', tail) if part.strip()]
