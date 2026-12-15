# -*- coding: utf-8 -*-
"""Shared failure reasons for employee sync (human-readable)."""

# Keep messages stable; the HRMS wizard shows them in the XLSX Reason column.
REASON_NAME_REQUIRED = 'Name is required.'
REASON_ID_REQUIRED = 'Employee ID is required.'
REASON_ALREADY_EXISTS = (
    'Employee ID already exists on the company ERP (including archived). Sync is create-only.'
)
REASON_MOBILE_FORMAT = (
    'Work Mobile must start with 01 and be exactly 11 digits '
    '(example: 01712345678).'
)
REASON_MOBILE_DUPLICATE = (
    'Work Mobile already exists on another employee or contact. '
    'Use a unique number that starts with 01 and is exactly 11 digits.'
)
REASON_EMAIL_FORMAT = (
    'Work Email must be a valid address (example: name@company.com).'
)
REASON_EMAIL_DUPLICATE = (
    'Work Email already exists on another employee. Use a unique address or leave it empty.'
)
REASON_LOCATION_REQUIRED = (
    'Job Location is required. Set Location Code on the HRMS work location to the '
    'company ERP Location No (store_no), for example WBL017.'
)
REASON_LOCATION_UNMATCHED = (
    'Job Location did not match a Location No on the company ERP (or matched more than one). '
    'Fix the Location Code on HRMS so it matches exactly one stock location Location No.'
)
REASON_LOGIN_DUPLICATE = (
    'Employee ID already exists as a user login. '
    'Use a unique Employee ID or archive/remove the existing user first.'
)
