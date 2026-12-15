# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

_DIGITS_ONLY = re.compile(r'^[0-9]+$')
# VAT UNITID span: assign 10001+; keep only existing unique 5-digit codes in 10000–99999.
_SPAN_ASSIGN_MIN = 10001
_SPAN_ID_MIN = 10000
_SPAN_ID_MAX = 99999


class UoM(models.Model):
    _inherit = 'uom.uom'

    unique_identifier = fields.Char(
        string='Unique Identifier',
        copy=False,
        index=True,
        help='Numeric VAT UNITID / UNITCODE (digits only). Must be unique among all units, including inactive.',
    )
    unit_sync_ok = fields.Boolean(
        string='VAT Unit Sync OK',
        default=False,
        copy=False,
        help='True after a successful VAT API unit send for this UoM.',
    )

    _sql_constraints = [
        ('uom_unique_identifier_uniq', 'unique(unique_identifier)',
         'This unique identifier is already used on another unit of measure.'),
    ]

    @api.model
    def _normalize_unique_identifier(self, value):
        if value is False or value is None:
            return value
        if isinstance(value, str):
            value = value.strip()
            return value or False
        return value

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'unique_identifier' in vals:
                vals['unique_identifier'] = self._normalize_unique_identifier(vals['unique_identifier'])
        return super(UoM, self).create(vals_list)

    def write(self, vals):
        if 'unique_identifier' in vals:
            vals = dict(vals)
            vals['unique_identifier'] = self._normalize_unique_identifier(vals['unique_identifier'])
        return super(UoM, self).write(vals)

    @api.constrains('unique_identifier')
    def _check_unique_identifier(self):
        for uom in self:
            identifier = uom.unique_identifier
            if not identifier:
                continue
            if not _DIGITS_ONLY.match(identifier):
                raise ValidationError(_(
                    'Unique identifier must contain digits only (VAT MSSQL UNITID). '
                    'Got "%s" on %s.'
                ) % (identifier, uom.display_name))

    @api.model
    def _parse_numeric_unique_identifier(self, value):
        """Return stripped digit string or None (invalid / empty)."""
        identifier = self._normalize_unique_identifier(value)
        if not identifier or not _DIGITS_ONLY.match(identifier):
            return None
        return identifier

    @api.model
    def _is_preservable_span_unique_identifier(self, parsed):
        """True if parsed digits are a unique VAT span code (10000–99999)."""
        if not parsed:
            return False
        try:
            n = int(parsed)
        except ValueError:
            return False
        return _SPAN_ID_MIN <= n <= _SPAN_ID_MAX

    @api.model
    def _vat_set_unit_sync_ok_uoms(self, uoms):
        to_mark = uoms.sudo().filtered(lambda uom: not uom.unit_sync_ok)
        if to_mark:
            to_mark.write({'unit_sync_ok': True})
        return to_mark

    @api.model
    def _vat_set_unit_sync_ok_by_codes(self, codes):
        """Mark units sync_ok when VAT accepted their UNITCODE values."""
        normalized = {
            (code or '').strip().upper()
            for code in codes
            if (code or '').strip()
        }
        if not normalized:
            return self.browse()
        candidates = self.sudo().with_context(active_test=False).search([
            ('unit_sync_ok', '=', False),
            ('unique_identifier', '!=', False),
        ])
        uoms = candidates.filtered(
            lambda uom: (uom.unique_identifier or '').strip().upper() in normalized
        )
        return self._vat_set_unit_sync_ok_uoms(uoms)

    def action_open_vat_reset_unit_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        if not self:
            raise UserError(_('Select at least one unit of measure.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reset VAT unit sync'),
            'res_model': 'vat.unit.sync.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_uom_ids': [(6, 0, self.ids)],
            },
        }

    @api.model
    def action_vat_backfill_unit_sync_ok(self):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        codes = self.env['vat.api.sent.code'].sudo().search([
            ('target_model', '=', 'unit'),
        ]).mapped('code')
        marked = self._vat_set_unit_sync_ok_by_codes(codes)
        states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'unit'),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'uom.uom'),
        ])
        from_state = self._vat_set_unit_sync_ok_uoms(
            self.browse(states.mapped('res_id')).exists(),
        )
        total = len(marked | from_state)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync backfill'),
                'message': _(
                    'Set unit_sync_ok on %s unit(s) from sent unit codes.'
                ) % total,
                'type': 'success',
                'sticky': False,
            },
        }

    @api.model
    def assign_integer_unique_identifiers(self):
        """Assign next free 5-digit span unique_identifier to every UoM (see tools docstring)."""
        Uom = self.with_context(active_test=False)
        all_uoms = Uom.search([], order='id')

        used = set()
        keep = {}  # uom.id -> digit string to keep

        for uom in all_uoms:
            parsed = Uom._parse_numeric_unique_identifier(uom.unique_identifier)
            if (
                parsed
                and Uom._is_preservable_span_unique_identifier(parsed)
                and parsed not in used
            ):
                used.add(parsed)
                keep[uom.id] = parsed

        span_used = [int(x) for x in used if _SPAN_ID_MIN <= int(x) <= _SPAN_ID_MAX]
        max_span = max(span_used) if span_used else (_SPAN_ASSIGN_MIN - 1)
        next_free = max(max_span + 1, _SPAN_ASSIGN_MIN)

        for uom in all_uoms:
            if uom.id in keep:
                continue
            while next_free <= _SPAN_ID_MAX and str(next_free) in used:
                next_free += 1
            if next_free > _SPAN_ID_MAX:
                raise ValidationError(_(
                    'No free VAT span unique identifier left in range %s–%s.'
                ) % (_SPAN_ASSIGN_MIN, _SPAN_ID_MAX))
            keep[uom.id] = str(next_free)
            used.add(str(next_free))
            next_free += 1

        for uom in all_uoms:
            new_val = keep[uom.id]
            if (uom.unique_identifier or '') != new_val:
                uom.write({'unique_identifier': new_val})
        return True
