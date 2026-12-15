# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from collections import defaultdict

from odoo import api, fields, models

from .vat_sale_syncstate_grain_mixin import VatSaleSyncstateGrainReportMixin


class VatPurchaseSyncstateGrainReportMixin(VatSaleSyncstateGrainReportMixin):
    """PURCHASEINFO grain rows from ``vat_api_sent`` receipts + ``vat.sync.state`` snapshots."""

    _name = 'vat.purchase.syncstate.grain.report.mixin'
    _description = 'VAT purchase sync-state grain report (mixin)'

    SYNC_TARGET = 'purchase'

    @api.model
    def _sync_target(self):
        return self.SYNC_TARGET

    @api.model
    def _product_code_for_line(self, move_line):
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'purchase'})
        return send_wizard._vat_purchase_product_code_key(move_line) or ''

    @api.model
    def _grain_sent_snapshot(self, picking, product_code, group_lines=None):
        State = self.env['vat.sync.state'].sudo()
        target = self._sync_target()
        group_lines = group_lines or self.env['stock.move.line'].browse()
        grain_state = State.search([
            ('target', '=', target),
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
            ('target', '=', target),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', 'in', group_lines.ids),
            ('status', '=', 'sent_ok'),
        ])
        return self._aggregate_sent_snapshot(line_states, group_lines=group_lines)

    def _sent_move_lines_domain(self):
        self.ensure_one()
        start, end = self._datetime_range()
        domain = [
            ('purchase_sync_ok', '=', True),
            ('qty_done', '>', 0),
            ('picking_id.vat_api_sent', '=', True),
            ('picking_id.purchase_id', '!=', False),
            ('picking_id.state', '=', 'done'),
            ('picking_id.picking_type_id.code', '=', 'incoming'),
            ('picking_id.move_lines.origin_returned_move_id', '=', False),
            ('picking_id.date_done', '>=', start),
            ('picking_id.date_done', '<=', end),
            ('picking_id.company_id', '=', self.env.company.id),
        ]
        return domain

    def _build_sent_purchase_lines_payload(self):
        """One row per (CHALLAN_BENO, ITEM_CODE); amounts from ``vat.sync.state``."""
        self.ensure_one()
        MoveLine = self.env['stock.move.line'].sudo()
        lines = MoveLine.search(self._sent_move_lines_domain(), order='picking_id, id')
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'purchase'})
        lines = lines.filtered(
            lambda line: send_wizard._vat_product_is_finished_goods(line.product_id)
        )
        groups = defaultdict(lambda: {'lines': MoveLine.browse()})

        for line in lines:
            picking = line.picking_id
            product_code = self._product_code_for_line(line)
            if not product_code:
                continue
            key = (picking.name, product_code)
            groups[key]['lines'] |= line

        details = []
        receipt_names = set()
        product_codes = set()

        for (challan, product_code), bucket in sorted(groups.items(), key=lambda item: item[0]):
            group_lines = bucket['lines']
            if not group_lines:
                continue
            picking = group_lines[0].picking_id
            product = group_lines[0].product_id
            po = picking.purchase_id
            partner = po.partner_id if po else picking.partner_id
            receipt_names.add(challan)
            product_codes.add(product_code)

            quantity, unit_price, total = self._grain_sent_snapshot(
                picking, product_code, group_lines=group_lines,
            )
            vat_rate = send_wizard._vat_supplier_vat_rate(product)
            vat_rate = float(vat_rate) if vat_rate is not None else 0.0

            details.append({
                'challan_beno': challan or '',
                'receive_date': (
                    fields.Datetime.to_string(picking.date_done) if picking.date_done else ''
                ),
                'pono': po.name if po else '',
                'product_code': product_code,
                'product_name': product.display_name or '',
                'quantity': quantity,
                'unit_price': unit_price,
                'vat_rate': vat_rate,
                'total': total,
                'amtexamvat': float(po.sudo().amtexamvat) if po else 0.0,
                'vat_amt': float(po.sudo().vat_amt) if po else 0.0,
                'api_eligible': bool(picking.vat_api_eligible),
                'api_sent': bool(picking.vat_api_sent),
                'partner_name': partner.name if partner else '',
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
                'receipt_count': len(receipt_names),
                'product_count': len(product_codes),
                'total_qty': total_qty,
                'total_amount': total_amount,
            },
            'details': details,
        }