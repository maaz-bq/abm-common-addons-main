# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Refresh-only Sale / Purchase VAT ops dashboards (client-action aggregators)."""

import logging
from datetime import timedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class VatOpsDashboard(models.AbstractModel):
    _name = 'vat.ops.dashboard'
    _description = 'VAT Sale/Purchase ops dashboard'

    @api.model
    def _parse_filters(self, filters):
        filters = filters or {}
        date_from = filters.get('date_from')
        date_to = filters.get('date_to')
        if date_from:
            date_from = fields.Date.to_date(date_from)
        if date_to:
            date_to = fields.Date.to_date(date_to)
        if not date_from or not date_to:
            today = fields.Date.context_today(self)
            if isinstance(today, str):
                today = fields.Date.from_string(today)
            date_from = date_from or today.replace(day=1)
            date_to = date_to or today
        if date_to < date_from:
            date_from, date_to = date_to, date_from
        company_id = filters.get('company_id') or False
        if company_id:
            try:
                company_id = int(company_id)
            except (TypeError, ValueError):
                company_id = False
        return date_from, date_to, company_id

    @api.model
    def _datetime_bounds(self, date_from, date_to):
        start = fields.Datetime.to_datetime(date_from)
        end = fields.Datetime.to_datetime(date_to) + timedelta(days=1, microseconds=-1)
        return start, end

    @api.model
    def _sale_done_domain(self, date_from, date_to, company_id):
        start, end = self._datetime_bounds(date_from, date_to)
        domain = [
            ('sale_id', '!=', False),
            ('state', '=', 'done'),
            ('picking_type_code', '=', 'outgoing'),
            ('move_lines.origin_returned_move_id', '=', False),
            ('date_done', '>=', fields.Datetime.to_string(start)),
            ('date_done', '<=', fields.Datetime.to_string(end)),
        ]
        if company_id:
            domain.append(('company_id', '=', company_id))
        return domain

    @api.model
    def _purchase_done_domain(self, date_from, date_to, company_id):
        start, end = self._datetime_bounds(date_from, date_to)
        domain = [
            ('purchase_id', '!=', False),
            ('state', '=', 'done'),
            ('picking_type_code', '=', 'incoming'),
            ('move_lines.origin_returned_move_id', '=', False),
            ('date_done', '>=', fields.Datetime.to_string(start)),
            ('date_done', '<=', fields.Datetime.to_string(end)),
        ]
        if company_id:
            domain.append(('company_id', '=', company_id))
        return domain

    @api.model
    def _format_amount(self, amount):
        return '{:,.2f}'.format(float(amount or 0.0))

    @api.model
    def _tile(self, key, label, amount, color, action, count=0):
        amount = float(amount or 0.0)
        return {
            'key': key,
            'label': label,
            'value': round(amount, 2),
            'value_display': self._format_amount(amount),
            'count': int(count or 0),
            'color': color,
            'action': action,
        }

    @api.model
    def _picking_action(self, name, domain):
        return {
            'name': name,
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'views': [[False, 'list'], [False, 'form']],
            'domain': domain,
            'target': 'current',
        }

    @api.model
    def _sale_line_subtotal(self, move_line):
        """Sale subtotal = qty_done × product list_price (same as SALESINFO UNIT_PRICE)."""
        if not move_line.product_id or move_line.qty_done <= 0:
            return 0.0
        return float(move_line.qty_done) * float(move_line.product_id.list_price or 0.0)

    @api.model
    def _purchase_line_subtotal(self, move_line):
        """Purchase subtotal = qty_done × PO line unit price."""
        if not move_line.product_id or move_line.qty_done <= 0:
            return 0.0
        po_line = move_line.move_id.purchase_line_id
        unit = float(po_line.price_unit) if po_line else 0.0
        return float(move_line.qty_done) * unit

    @api.model
    def _sum_sale_amount(self, pickings, sync_ok_only=False):
        total = 0.0
        for picking in pickings:
            for line in picking.move_line_ids:
                if sync_ok_only and not line.sale_sync_ok:
                    continue
                total += self._sale_line_subtotal(line)
        return total

    @api.model
    def _sum_purchase_amount(self, pickings, sync_ok_only=False):
        total = 0.0
        for picking in pickings:
            for line in picking.move_line_ids:
                if sync_ok_only and not line.purchase_sync_ok:
                    continue
                total += self._purchase_line_subtotal(line)
        return total

    @api.model
    def get_sale_dashboard_data(self, filters=None):
        date_from, date_to, company_id = self._parse_filters(filters)
        domain = self._sale_done_domain(date_from, date_to, company_id)
        Picking = self.env['stock.picking'].sudo()
        done = Picking.search(domain)
        eligible_domain = domain + [('vat_api_eligible', '=', True)]
        eligible = Picking.search(eligible_domain)
        sent_domain = domain + [
            ('move_line_ids.sale_sync_ok', '=', True),
            ('move_line_ids.qty_done', '>', 0),
        ]
        sent = Picking.search(sent_domain)

        done_amt = self._sum_sale_amount(done)
        eligible_amt = self._sum_sale_amount(eligible)
        sent_amt = self._sum_sale_amount(sent, sync_ok_only=True)

        _logger.info(
            'VAT sale dashboard amounts: done=%.2f eligible=%.2f sent=%.2f '
            '(pickings %s/%s/%s, %s..%s)',
            done_amt, eligible_amt, sent_amt,
            len(done), len(eligible), len(sent), date_from, date_to,
        )
        return {
            'tiles': [
                self._tile(
                    'sale_done',
                    _('Sales deliveries done — total amount'),
                    done_amt,
                    'blue',
                    self._picking_action(_('Sales deliveries done'), domain),
                    count=len(done),
                ),
                self._tile(
                    'sale_eligible',
                    _('VAT API eligible — total amount'),
                    eligible_amt,
                    'green',
                    self._picking_action(
                        _('Eligible sales deliveries'), eligible_domain,
                    ),
                    count=len(eligible),
                ),
                self._tile(
                    'sale_sent',
                    _('Sent to VAT API (sale_sync_ok) — total amount'),
                    sent_amt,
                    'orange',
                    self._picking_action(
                        _('Sales deliveries with sale_sync_ok'), sent_domain,
                    ),
                    count=len(sent),
                ),
            ],
            'sections': [],
            'meta': {
                'computed_at': fields.Datetime.to_string(
                    fields.Datetime.context_timestamp(self, fields.Datetime.now()),
                ),
                'filters_echo': {
                    'date_from': fields.Date.to_string(date_from),
                    'date_to': fields.Date.to_string(date_to),
                    'company_id': company_id or False,
                },
            },
        }

    @api.model
    def get_purchase_dashboard_data(self, filters=None):
        date_from, date_to, company_id = self._parse_filters(filters)
        domain = self._purchase_done_domain(date_from, date_to, company_id)
        Picking = self.env['stock.picking'].sudo()
        done = Picking.search(domain)
        eligible_domain = domain + [('vat_api_eligible', '=', True)]
        eligible = Picking.search(eligible_domain)
        sent_domain = domain + [
            ('move_line_ids.purchase_sync_ok', '=', True),
            ('move_line_ids.qty_done', '>', 0),
        ]
        sent = Picking.search(sent_domain)

        done_amt = self._sum_purchase_amount(done)
        eligible_amt = self._sum_purchase_amount(eligible)
        sent_amt = self._sum_purchase_amount(sent, sync_ok_only=True)

        _logger.info(
            'VAT purchase dashboard amounts: done=%.2f eligible=%.2f sent=%.2f '
            '(pickings %s/%s/%s, %s..%s)',
            done_amt, eligible_amt, sent_amt,
            len(done), len(eligible), len(sent), date_from, date_to,
        )
        return {
            'tiles': [
                self._tile(
                    'purchase_done',
                    _('Purchase receipts done — total amount'),
                    done_amt,
                    'blue',
                    self._picking_action(_('Purchase receipts done'), domain),
                    count=len(done),
                ),
                self._tile(
                    'purchase_eligible',
                    _('VAT API eligible — total amount'),
                    eligible_amt,
                    'green',
                    self._picking_action(
                        _('Eligible purchase receipts'), eligible_domain,
                    ),
                    count=len(eligible),
                ),
                self._tile(
                    'purchase_sent',
                    _('Sent to VAT API (purchase_sync_ok) — total amount'),
                    sent_amt,
                    'orange',
                    self._picking_action(
                        _('Purchase receipts with purchase_sync_ok'), sent_domain,
                    ),
                    count=len(sent),
                ),
            ],
            'sections': [],
            'meta': {
                'computed_at': fields.Datetime.to_string(
                    fields.Datetime.context_timestamp(self, fields.Datetime.now()),
                ),
                'filters_echo': {
                    'date_from': fields.Date.to_string(date_from),
                    'date_to': fields.Date.to_string(date_to),
                    'company_id': company_id or False,
                },
            },
        }
