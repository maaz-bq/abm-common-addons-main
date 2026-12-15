# -*- coding: utf-8 -*-
import odoo.release
from odoo import _
from odoo.exceptions import AccessDenied, UserError


def confirm_password(env, password):
    """Re-check the current user's password. Never log the password."""
    if not password:
        raise UserError(_('Enter your password to confirm.'))
    try:
        if odoo.release.version_info[0] >= 18:
            env.user._check_credentials(
                {'type': 'password', 'password': password},
                {'interactive': True},
            )
        else:
            env.user._check_credentials(password)
    except AccessDenied:
        raise UserError(_('Incorrect password.'))
