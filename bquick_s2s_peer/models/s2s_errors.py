# -*- coding: utf-8 -*-
from odoo.exceptions import UserError


class S2SPeerError(UserError):
    """Outbound call failed. Shown to the user; must not contain the token."""


class S2SPeerAuthError(Exception):
    """Inbound authentication failed."""

    def __init__(self, message, status=401):
        super(S2SPeerAuthError, self).__init__(message)
        self.status = status
