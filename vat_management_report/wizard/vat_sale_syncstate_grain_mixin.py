# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from odoo.addons.vat_management.models.vat_api_http import product_vat_code


class VatSaleSyncstateGrainReportMixin(models.AbstractModel):
    """SALESINFO grain rows from ``vat_api_sent`` deliveries + ``vat.sync.state`` snapshots."""

    _name = 'vat.sale.syncstate.grain.report.mixin'
    _description = 'VAT sale sync-state grain report (mixin)'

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

    @api.model
    def _mobile_customer_type_labels(self):
        field_info = self.env['res.partner'].fields_get(['mobile_customer_type'])
        return dict(field_info['mobile_customer_type']['selection'])

    @api.model
    def _product_code_for_line(self, move_line):
        code = product_vat_code(move_line.product_id)
        if code:
            return code
        template = move_line.product_id.product_tmpl_id
        for candidate in (getattr(template, 'product_code', None), move_line.product_id.default_code):
            if candidate and str(candidate).strip() and candidate != '/':
                return str(candidate).strip()
        return ''

    @api.model
    def _best_sale_state_for_line(self, line_id, states):
        """Prefer ``sent_ok`` + price snapshot; else latest ``sent_ok``; else newest row."""
        candidates = [
            state for state in states
            if state.res_id == line_id and state.status != 'cancel'
        ]
        if not candidates:
            return None
        with_snap = [s for s in candidates if s.sent_price_snapshot]
        if with_snap:
            return max(
                with_snap,
                key=lambda s: s.sent_at or s.write_date or s.id,
            )
        sent_ok = [s for s in candidates if s.status == 'sent_ok']
        if sent_ok:
            return max(sent_ok, key=lambda s: s.sent_at or s.id)
        return max(candidates, key=lambda s: s.id)

    @api.model
    def _grain_sent_snapshot(self, picking, product_code, group_lines=None):
        """Canonical sent qty/amount for one SALESINFO grain (picking + product code)."""
        State = self.env['vat.sync.state'].sudo()
        group_lines = group_lines or self.env['stock.move.line'].browse()
        grain_state = State.search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.picking'),
            ('res_id', '=', picking.id),
            ('sub_key', '=', product_code),
            ('status', '=', 'sent_ok'),
        ], order='sent_at desc, id desc', limit=1)
        if grain_state and grain_state.sent_price_snapshot:
            qty = float(grain_state.sent_product_qty or 0.0)
            unit = float(grain_state.sent_unit_price or 0.0)
            total = float(grain_state.sent_line_amount or 0.0)
            if not total and qty and unit:
                total = qty * unit
            elif not unit and qty and total:
                unit = total / qty
            return qty, unit, total
        if not group_lines:
            return 0.0, 0.0, 0.0
        line_states = State.search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', 'in', group_lines.ids),
            ('status', '=', 'sent_ok'),
        ])
        return self._aggregate_sent_snapshot(line_states, group_lines=group_lines)

    @api.model
    def _aggregate_sent_snapshot(self, states, group_lines=None):
        """Sum ``vat.sync.state`` sent snapshots for a SALESINFO grain (no move-line qty fallback)."""
        states = states.exists()
        chosen = []
        if states and group_lines:
            for line in group_lines:
                state = self._best_sale_state_for_line(line.id, states)
                if state:
                    chosen.append(state)
        if not chosen:
            return 0.0, 0.0, 0.0

        # Ignore sent_ok rows with no stored snapshot (e.g. sibling lines marked OK later).
        snap_states = [state for state in chosen if state.sent_price_snapshot]
        if not snap_states:
            return 0.0, 0.0, 0.0

        qtys = [float(state.sent_product_qty or 0.0) for state in snap_states]
        amounts = [float(state.sent_line_amount or 0.0) for state in snap_states]
        unit_prices = [
            float(state.sent_unit_price)
            for state in snap_states
            if state.sent_unit_price
        ]
        # One SALESINFO POST per grain: each snapshotted move line may store the full grain.
        if (
            len(snap_states) > 1
            and len(set(qtys)) == 1
            and len(set(amounts)) == 1
            and qtys[0]
        ):
            qty = qtys[0]
            total = amounts[0]
        else:
            qty = sum(qtys)
            total = sum(amounts)
        if len(unit_prices) == 1:
            unit = unit_prices[0]
        elif qty:
            unit = total / qty
        elif unit_prices:
            unit = max(unit_prices)
        else:
            unit = 0.0
        if not total and qty and unit:
            total = qty * unit
        return float(qty), float(unit), float(total)

    def _sent_move_lines_domain(self):
        self.ensure_one()
        start, end = self._datetime_range()
        domain = [
            ('sale_sync_ok', '=', True),
            ('qty_done', '>', 0),
            ('picking_id.vat_api_sent', '=', True),
            ('picking_id.state', '=', 'done'),
            ('picking_id.picking_type_id.code', '=', 'outgoing'),
            ('picking_id.date_done', '>=', start),
            ('picking_id.date_done', '<=', end),
        ]
        domain.append(('picking_id.company_id', '=', self.env.company.id))
        return domain

    def _build_sent_sale_lines_payload(self):
        """One row per (ORDERNO, PRODUCT_CODE); amounts from ``vat.sync.state``."""
        self.ensure_one()
        MoveLine = self.env['stock.move.line'].sudo()
        lines = MoveLine.search(self._sent_move_lines_domain(), order='picking_id, id')
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        lines = lines.filtered(
            lambda line: send_wizard._vat_product_is_finished_goods(line.product_id)
        )
        type_labels = self._mobile_customer_type_labels()
        groups = defaultdict(lambda: {'lines': MoveLine.browse()})

        for line in lines:
            picking = line.picking_id
            product_code = self._product_code_for_line(line)
            if not product_code:
                continue
            key = (picking.name, product_code)
            groups[key]['lines'] |= line

        details = []
        picking_names = set()
        product_codes = set()

        for (orderno, product_code), bucket in sorted(groups.items(), key=lambda item: item[0]):
            group_lines = bucket['lines']
            if not group_lines:
                continue
            picking = group_lines[0].picking_id
            product = group_lines[0].product_id
            picking_names.add(orderno)
            product_codes.add(product_code)

            quantity, sale_price, total = self._grain_sent_snapshot(
                picking, product_code, group_lines=group_lines,
            )
            vat_rate = send_wizard._vat_product_vat_rate(product)
            vat_rate = float(vat_rate) if vat_rate is not None else 0.0
            partner = picking.partner_id
            commercial = partner.commercial_partner_id if partner else partner
            mct = commercial.mobile_customer_type if commercial else False

            details.append({
                'orderno': orderno or '',
                'delivery_date': (
                    fields.Datetime.to_string(picking.date_done) if picking.date_done else ''
                ),
                'product_code': product_code,
                'product_name': product.display_name or '',
                'quantity': quantity,
                'list_price': sale_price,
                'vat_rate': vat_rate,
                'total': total,
                'api_eligible': bool(picking.vat_api_eligible),
                'api_sent': bool(picking.vat_api_sent),
                'partner_name': partner.name if partner else '',
                'mobile_customer_type': type_labels.get(mct, mct or ''),
                'company_name': (
                    picking.company_id.display_name if picking.company_id else ''
                ),
            })

        total_qty = sum(row['quantity'] for row in details)
        total_amount = sum(row['total'] for row in details)
        return {
            'date_from': fields.Date.to_string(self.date_from),
            'date_to': fields.Date.to_string(self.date_to),
            'generated_at': fields.Datetime.to_string(fields.Datetime.now()),
            'company_name': self.env.company.display_name,
            'overview': {
                'row_count': len(details),
                'delivery_count': len(picking_names),
                'product_count': len(product_codes),
                'total_qty': total_qty,
                'total_amount': total_amount,
            },
            'details': details,
        }
