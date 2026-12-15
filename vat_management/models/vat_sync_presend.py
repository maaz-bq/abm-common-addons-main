# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Pre-send hold rules (Odoo sender plan §7)."""

from odoo import _

from odoo.addons.vat_management.models.vat_api_http import (
    KEY_PARTS,
    product_vat_code,
    row_key,
    unit_identifier_value,
)

# MSSQL nvarchar lengths used in mapping (extend as doc 18 grows).
NVARCHAR_MAX_LEN = {
    'SUPPLIER_CODE': 50,
    'ITEM_CODE': 50,
    'CUSTOMERCODE': 50,
    'PRODUCT_CODE': 50,
    'MATERIAL_CODE': 50,
}

QTY_FIELDS = (
    'PRODUCT_QTY', 'QUANTITY', 'RECEIVE_QTY', 'ITEM_QTY',
)
MANDATORY_DATE_FIELDS_BY_TARGET = {
    'sale': ('DELIVERYDATE',),
    'purchase': ('RECEIVE_DATE',),
    'credit_note': ('NOTE_DATE',),
}
INT_FIELDS = ('UNITID', 'MAT_UNITID', 'TARRIFTYPE', 'VAT_TYPE', 'PARTYTYPEID')

PARTY_TYPE_ALLOWED = set(range(1, 9))
PURCHASE_TYPE_ALLOWED = {1, 2}
# API doc: NOTE_TYPE, OPENING_TYPE, WASTAGE_TYPE must equal 1 when sent.
# SALES_TYPEID uses sale.order vat_sales_type_id (DEC-086).
CONST_TYPE_ONE_FIELDS = {
    'credit_note': ('NOTE_TYPE',),
    'opening_stock': ('OPENING_TYPE',),
    'wastage': ('WASTAGE_TYPE',),
}


def _key_whitespace_invalid(row, target):
    parts = KEY_PARTS.get(target) or ()
    for name in parts:
        raw = row.get(name)
        if raw is None:
            continue
        text = str(raw)
        if text != text.strip() or text.strip() == '/':
            return name, text
    return None, None


def check_presend(state, row):
    """Return (hold_code, message) or (False, '') if OK."""
    target = state.target
    field_name, bad = _key_whitespace_invalid(row, target)
    if field_name:
        return 'H-KEY', _('Key field %s has invalid whitespace or "/": %r') % (field_name, bad)

    code = row_key(target, row)
    if not code:
        return 'H-KEY', _('Missing or blank business key for this row.')

    dup = state._check_duplicate_code(row)
    if dup:
        return 'H-DUP-CODE', dup

    if target in ('product', 'raw_material'):
        record = state.env[state.res_model].sudo().browse(state.res_id)
        uom = record.uom_id if record.exists() else False
        unit_field = 'UNITID' if target == 'product' else 'MAT_UNITID'
        unit_val = row.get(unit_field)
        if unit_val is None and uom:
            unit_val = unit_identifier_value(uom)
        if unit_val is None:
            return 'H-UNIT', _('Unit of measure has no numeric unique identifier (VAT %s).') % unit_field
        if not isinstance(unit_val, int) or unit_val < 0 or unit_val > 2 ** 53 - 1:
            return 'H-TYPE', _('%s must be a whole number within API range.') % unit_field

    for int_field in INT_FIELDS:
        if int_field not in row or row.get(int_field) is None:
            continue
        val = row.get(int_field)
        if not isinstance(val, int) or isinstance(val, bool):
            return 'H-TYPE', _('%s must be a JSON integer.') % int_field

    for col, max_len in NVARCHAR_MAX_LEN.items():
        if col not in row or row.get(col) is None:
            continue
        text = str(row.get(col))
        if len(text) > max_len:
            return 'H-LEN', _('%s exceeds %s characters.') % (col, max_len)

    for qty_field in QTY_FIELDS:
        if qty_field not in row or row.get(qty_field) is None:
            continue
        try:
            qty = float(row.get(qty_field))
        except (TypeError, ValueError):
            return 'H-NEG', _('%s is not a valid quantity.') % qty_field
        if qty < 0:
            return 'H-NEG', _('%s must not be negative.') % qty_field

    if 'PARTYTYPEID' in row and row['PARTYTYPEID'] is not None:
        if row['PARTYTYPEID'] not in PARTY_TYPE_ALLOWED:
            return 'H-CODELIST', _('PARTYTYPEID must be between 1 and 8.')

    if 'PURCHASE_TYPE' in row and row['PURCHASE_TYPE'] is not None:
        if row['PURCHASE_TYPE'] not in PURCHASE_TYPE_ALLOWED:
            return 'H-CODELIST', _('PURCHASE_TYPE must be 1 or 2.')

    for field_name in CONST_TYPE_ONE_FIELDS.get(target, ()):
        if field_name not in row or row.get(field_name) is None:
            continue
        if row.get(field_name) != 1:
            return 'H-CODELIST', _('%s must be 1 for this route.') % field_name

    for date_field in MANDATORY_DATE_FIELDS_BY_TARGET.get(target, ()):
        val = row.get(date_field)
        if val is None or (isinstance(val, str) and not val.strip()):
            return 'H-DATE', _('Mandatory date %s is missing.') % date_field

    # Upstream masters (customer/product/…) are enforced by the VAT API / MSSQL.
    # Do not block the whole target drain on any open vat.sync.state for those
    # masters — missing refs come back as API errors on the POST.
    # dep = state._check_upstream()
    # if dep:
    #     return 'H-REF', dep

    return False, ''
