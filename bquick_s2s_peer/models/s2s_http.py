# -*- coding: utf-8 -*-
import ast
import re
from urllib.parse import urlsplit


# Not application/json. Odoo 13 treats that content type as JSON-RPC and
# will not deliver the raw body to a type='http' route.
REQUEST_CONTENT_TYPE = 'application/vnd.s2s-peer+json'


def normalize_code(code):
    return (code or '').strip().upper()


def check_domain(url):
    """Return an error code, or None when the domain URL is acceptable."""
    parts = urlsplit((url or '').strip())
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        return 'scheme'
    if parts.username or parts.password:
        return 'credentials'
    if parts.query or parts.fragment:
        return 'query'
    return None


def join_url(base_url, path):
    base = (base_url or '').strip().rstrip('/')
    path = (path or '').strip()
    if not path.startswith('/'):
        path = '/' + path
    return base + path


_EMPLOYEE_PROBLEM = re.compile(r'Employee ID (\S+): missing ([^.]+)\.')
_FIELD_LABELS = {
    'work_location_id': 'Job Location',
    'company_id': 'Company',
    'partner': 'Address',
    'employee': 'the employee record',
}


def user_error_text(exc):
    """Odoo 13 ``str(UserError)`` is ``('message', '')``. Return the message."""
    name = getattr(exc, 'name', None)
    if isinstance(name, str) and name.strip():
        return name
    args = getattr(exc, 'args', None)
    if args and isinstance(args[0], str) and args[0].strip():
        return args[0]
    return plain_peer_message('%s' % exc)


def plain_peer_message(text):
    """Turn an Odoo 13 exception dump into one readable sentence."""
    text = (text or '').strip()
    if len(text) >= 2 and text[0] == '(' and text[-1] == ')':
        try:
            parsed = ast.literal_eval(text)
        except (SyntaxError, ValueError):
            parsed = None
        if (
            isinstance(parsed, tuple)
            and parsed
            and isinstance(parsed[0], str)
            and (len(parsed) == 1 or parsed[1] in ('', None))
        ):
            text = parsed[0].strip()
    return ' '.join(text.split())


def readable_peer_detail(text):
    """Group repeated employee-field errors into one sentence."""
    text = plain_peer_message(text)
    groups = {}
    other = []
    for piece in re.split(r'(?<=\.)\s+', text):
        piece = piece.strip()
        if not piece:
            continue
        match = _EMPLOYEE_PROBLEM.fullmatch(piece)
        if not match:
            other.append(piece if piece.endswith('.') else piece + '.')
            continue
        labels = tuple(
            _FIELD_LABELS.get(key.strip(), key.strip())
            for key in match.group(2).split(',')
        )
        groups.setdefault(labels, []).append(match.group(1))
    if not groups:
        return text
    parts = [
        'Open each employee on WBL and fill the missing data, then send again.',
    ]
    for labels, cards in groups.items():
        shown = ', '.join(cards[:40])
        extra = ''
        if len(cards) > 40:
            extra = ' (+%s more)' % (len(cards) - 40)
        if labels == ('the employee record',):
            parts.append('Not found on WBL (Employee ID): %s%s.' % (shown, extra))
        else:
            parts.append('Missing %s on WBL (Employee ID): %s%s.' % (
                ' and '.join(labels), shown, extra,
            ))
    parts.extend(other)
    return ' '.join(parts)


def public_detail(text, token):
    """Drop any text that might carry the secret or an Authorization header."""
    text = readable_peer_detail(text)
    if token and token in text:
        return ''
    lowered = text.lower()
    if 'authorization' in lowered or 'bearer ' in lowered:
        return ''
    return text[:800]
