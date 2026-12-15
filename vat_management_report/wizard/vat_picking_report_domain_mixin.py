# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Shared date/company helpers + done sale/purchase picking domains for reports."""

from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from odoo.addons.vat_management.models.vat_api_http import product_vat_code


class VatPickingReportDomainMixin(models.AbstractModel):
    _name = 'vat.picking.report.domain.mixin'
    _description = 'VAT picking report date/company + done domains'

    @api.model
    def _default_date_from(self):
        today = fields.Date.context_today(self)
        if isinstance(today, str):
            today = fields.Date.from_string(today)
        return today.replace(day=1)

    date_from = fields.Date(
        string='From Date',
        required=True,
        default=_default_date_from,
    )
    date_to = fields.Date(
        string='To Date',
        required=True,
        default=fields.Date.context_today,
    )

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for wizard in self:
            if wizard.date_from and wizard.date_to and wizard.date_to < wizard.date_from:
                raise ValidationError(_('From Date must be on or before To Date.'))

    def _datetime_range(self):
        self.ensure_one()
        start = fields.Datetime.to_datetime(self.date_from)
        end = fields.Datetime.to_datetime(self.date_to) + timedelta(days=1, microseconds=-1)
        return start, end

    def _company_domain_term(self):
        """Reports use the active company from the user session (no wizard picker)."""
        self.ensure_one()
        return [('company_id', '=', self.env.company.id)]

    def _sale_delivery_done_domain(self, date_filter=True):
        """Done outgoing SO deliveries, excluding returns."""
        self.ensure_one()
        domain = [
            ('sale_id', '!=', False),
            ('state', '=', 'done'),
            ('picking_type_code', '=', 'outgoing'),
            ('move_lines.origin_returned_move_id', '=', False),
        ]
        if date_filter:
            date_start, date_end = self._datetime_range()
            domain += [
                ('date_done', '>=', fields.Datetime.to_string(date_start)),
                ('date_done', '<=', fields.Datetime.to_string(date_end)),
            ]
        domain += self._company_domain_term()
        return domain

    def _purchase_receipt_done_domain(self, date_filter=True):
        """Done incoming PO receipts, excluding returns."""
        self.ensure_one()
        domain = [
            ('purchase_id', '!=', False),
            ('state', '=', 'done'),
            ('picking_type_code', '=', 'incoming'),
            ('move_lines.origin_returned_move_id', '=', False),
        ]
        if date_filter:
            date_start, date_end = self._datetime_range()
            domain += [
                ('date_done', '>=', fields.Datetime.to_string(date_start)),
                ('date_done', '<=', fields.Datetime.to_string(date_end)),
            ]
        domain += self._company_domain_term()
        return domain

    @api.model
    def _product_code(self, product, send_wizard=None):
        if send_wizard:
            code = send_wizard._product_vat_code(product) if hasattr(
                send_wizard, '_product_vat_code',
            ) else product_vat_code(product)
            if code:
                return code
        code = product_vat_code(product)
        if code:
            return code
        for candidate in (getattr(product, 'product_code', None), product.default_code):
            if candidate and str(candidate).strip() and candidate != '/':
                return str(candidate).strip()
        return ''

    @api.model
    def _vendor_tax_label(self, product):
        """``product.product.supplier_taxes_id`` names for reports."""
        if not product:
            return ''
        taxes = product.supplier_taxes_id
        if not taxes:
            return ''
        return ', '.join(
            taxes.sorted(key=lambda tax: tax.sequence or tax.id).mapped('name'),
        )

    @api.model
    def _partner_approve_state_label(self, partner):
        if not partner:
            return ''
        state = getattr(partner, 'state', False)
        if not state:
            return ''
        field_info = partner.fields_get(['state']).get('state') or {}
        labels = dict(field_info.get('selection') or [])
        return labels.get(state, state)

    def _company_label(self):
        self.ensure_one()
        return self.env.company.display_name

    def _payload_meta(self):
        self.ensure_one()
        return {
            'date_from': fields.Date.to_string(self.date_from),
            'date_to': fields.Date.to_string(self.date_to),
            'generated_at': fields.Datetime.to_string(
                fields.Datetime.context_timestamp(self, fields.Datetime.now()),
            ),
            'company_name': self._company_label(),
        }
