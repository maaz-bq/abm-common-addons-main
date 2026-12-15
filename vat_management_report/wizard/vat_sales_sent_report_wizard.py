# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class VatSalesSentReportWizard(models.TransientModel):
    _name = 'vat.sales.sent.report.wizard'
    _description = 'VAT Sales Sent Report'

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
    date_basis = fields.Selection(
        [
            ('sent_at', 'VAT sent date'),
            ('delivery', 'Delivery date'),
        ],
        string='Date filter on',
        required=True,
        default='sent_at',
        help='VAT sent date uses Phase 2 sync state timestamp; '
             'Delivery date uses done outgoing delivery date.',
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        domain="[('customer_rank', '>', 0)]",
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

    def _sent_sync_states(self):
        self.ensure_one()
        start, end = self._datetime_range()
        domain = [
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('status', '=', 'sent_ok'),
        ]
        if self.date_basis == 'sent_at':
            domain += [
                ('sent_at', '>=', start),
                ('sent_at', '<=', end),
            ]
        return self.env['vat.sync.state'].sudo().search(domain, order='sent_at, id')

    def _sent_move_lines(self):
        """Delivery move lines whose SALESINFO was accepted by the VAT API."""
        self.ensure_one()
        MoveLine = self.env['stock.move.line'].sudo()
        states = self._sent_sync_states()
        state_by_line = {state.res_id: state for state in states}

        if self.date_basis == 'sent_at':
            lines = MoveLine.browse(list(state_by_line)).exists()
        else:
            start, end = self._datetime_range()
            lines = MoveLine.search([
                ('sale_sync_ok', '=', True),
                ('picking_id.state', '=', 'done'),
                ('picking_id.picking_type_id.code', '=', 'outgoing'),
                ('qty_done', '>', 0),
                ('picking_id.date_done', '>=', start),
                ('picking_id.date_done', '<=', end),
            ], order='picking_id, id')
            if state_by_line:
                lines = lines | MoveLine.browse(list(state_by_line)).exists()

        lines = lines.filtered(
            lambda line: line.sale_sync_ok
            and line.qty_done > 0
            and line.product_id
            and line.picking_id
            and line.picking_id.state == 'done'
        )
        company = self.env.company
        lines = lines.filtered(
            lambda line: line.picking_id.company_id == company
        )
        if self.partner_id:
            lines = lines.filtered(
                lambda line: line.picking_id.partner_id == self.partner_id
            )
        if self.date_basis == 'delivery':
            date_from = self.date_from
            date_to = self.date_to
            lines = lines.filtered(
                lambda line: line.picking_id.date_done
                and date_from
                <= fields.Date.to_date(line.picking_id.date_done)
                <= date_to
            )
        return lines, state_by_line

    def _build_report_payload(self):
        self.ensure_one()
        lines, sync_state_by_line = self._sent_move_lines()
        price_state_by_line = self.env['vat.sync.state']._sale_sent_state_by_line_ids(
            lines.ids,
        )
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        invoice_map = wizard._vat_invoice_line_map_for_sale_move_lines(lines)
        grain_mixin = self.env['vat.sale.syncstate.grain.report.mixin']
        grain_unit_by_line = {}
        grain_groups = defaultdict(lambda: self.env['stock.move.line'].browse())
        for line in lines:
            try:
                code = wizard._vat_sale_product_code_key(line)
            except Exception:
                code = ''
            if code and line.picking_id:
                grain_groups[(line.picking_id.id, code)] |= line
        for (picking_id, product_code), group_lines in grain_groups.items():
            picking = group_lines[0].picking_id
            _gqty, unit_price, _gtotal = grain_mixin._grain_sent_snapshot(
                picking, product_code, group_lines=group_lines,
            )
            for group_line in group_lines:
                grain_unit_by_line[group_line.id] = unit_price

        details = []
        errors = []
        for line in lines.sorted(
            key=lambda move_line: (
                sync_state_by_line.get(move_line.id).sent_at
                if sync_state_by_line.get(move_line.id)
                else move_line.picking_id.date_done or fields.Datetime.now(),
                move_line.picking_id.name or '',
                move_line.id,
            )
        ):
            picking = line.picking_id
            partner = picking.partner_id
            product = line.product_id
            state = sync_state_by_line.get(line.id)
            price_state = price_state_by_line.get(line.id)
            invoice_line = invoice_map.get(line.id, self.env['account.move.line'])
            try:
                api_row = wizard._prepare_sale_row(line)
            except UserError as exc:
                errors.append({
                    'move_line_id': line.id,
                    'delivery': picking.name,
                    'product': product.display_name,
                    'error': str(exc),
                })
                continue

            qty = float(line.qty_done or 0.0)
            unit_price = grain_unit_by_line.get(line.id)
            if unit_price is None:
                if price_state and price_state.sent_price_snapshot:
                    unit_price = float(price_state.sent_unit_price or 0.0)
                else:
                    unit_price = float(api_row.get('UNIT_PRICE') or 0.0)
            line_value = qty * float(unit_price or 0.0)
            vat_rate = api_row.get('VAT_RATE')
            sent_at = state.sent_at if state and state.sent_at else False
            details.append({
                'sent_at': fields.Datetime.to_string(sent_at) if sent_at else '',
                'sent_date': fields.Date.to_string(fields.Date.to_date(sent_at))
                if sent_at
                else (fields.Date.to_string(fields.Date.to_date(picking.date_done))
                      if picking.date_done else ''),
                'salesinfo_id': api_row.get('SALESINFOID', ''),
                'delivery_no': api_row.get('ORDERNO') or picking.name,
                'delivery_date': api_row.get('DELIVERYDATE')
                or (fields.Date.to_string(fields.Date.to_date(picking.date_done))
                    if picking.date_done else ''),
                'customer_code': api_row.get('CUSTOMER_CODE', ''),
                'customer_name': partner.display_name if partner else '',
                'product_code': api_row.get('PRODUCT_CODE', ''),
                'product_name': product.display_name,
                'qty': qty,
                'unit_price': unit_price,
                'line_value': line_value,
                'vat_rate': float(vat_rate) if vat_rate is not None else '',
                'invoice': invoice_line.move_id.name if invoice_line else '',
                'sale_order': picking.sale_id.name if picking.sale_id else '',
                'picking_id': picking.id,
                'partner_id': partner.id if partner else 0,
                'product_id': product.id,
            })

        total_qty = sum(row['qty'] for row in details)
        total_value = sum(row['line_value'] for row in details)
        pickings = {row['delivery_no'] for row in details}
        products = {row['product_code'] for row in details if row['product_code']}
        customers = {row['customer_code'] for row in details if row['customer_code']}

        by_product = defaultdict(lambda: {
            'product_code': '',
            'product_name': '',
            'line_count': 0,
            'qty': 0.0,
            'value': 0.0,
        })
        by_customer = defaultdict(lambda: {
            'customer_code': '',
            'customer_name': '',
            'delivery_count': set(),
            'line_count': 0,
            'qty': 0.0,
            'value': 0.0,
        })
        by_delivery = defaultdict(lambda: {
            'delivery_no': '',
            'delivery_date': '',
            'customer_code': '',
            'customer_name': '',
            'line_count': 0,
            'qty': 0.0,
            'value': 0.0,
        })

        for row in details:
            pkey = row['product_code'] or str(row['product_id'])
            prod = by_product[pkey]
            prod['product_code'] = row['product_code']
            prod['product_name'] = row['product_name']
            prod['line_count'] += 1
            prod['qty'] += row['qty']
            prod['value'] += row['line_value']

            ckey = row['customer_code'] or str(row['partner_id'])
            cust = by_customer[ckey]
            cust['customer_code'] = row['customer_code']
            cust['customer_name'] = row['customer_name']
            cust['delivery_count'].add(row['delivery_no'])
            cust['line_count'] += 1
            cust['qty'] += row['qty']
            cust['value'] += row['line_value']

            dkey = row['delivery_no']
            deliv = by_delivery[dkey]
            deliv['delivery_no'] = row['delivery_no']
            deliv['delivery_date'] = row['delivery_date']
            deliv['customer_code'] = row['customer_code']
            deliv['customer_name'] = row['customer_name']
            deliv['line_count'] += 1
            deliv['qty'] += row['qty']
            deliv['value'] += row['line_value']

        product_rows = sorted(
            by_product.values(),
            key=lambda item: (-item['value'], item['product_code']),
        )
        customer_rows = []
        for item in by_customer.values():
            customer_rows.append({
                'customer_code': item['customer_code'],
                'customer_name': item['customer_name'],
                'delivery_count': len(item['delivery_count']),
                'line_count': item['line_count'],
                'qty': item['qty'],
                'value': item['value'],
            })
        customer_rows.sort(key=lambda item: (-item['value'], item['customer_code']))

        delivery_rows = sorted(
            by_delivery.values(),
            key=lambda item: (item['delivery_date'], item['delivery_no']),
        )

        return {
            'date_from': fields.Date.to_string(self.date_from),
            'date_to': fields.Date.to_string(self.date_to),
            'date_basis': dict(self._fields['date_basis'].selection)[self.date_basis],
            'company_name': self.env.company.display_name,
            'customer_filter': self.partner_id.display_name if self.partner_id else _('All'),
            'generated_at': fields.Datetime.to_string(fields.Datetime.now()),
            'overview': {
                'sales_line_count': len(details),
                'delivery_count': len(pickings),
                'product_count': len(products),
                'customer_count': len(customers),
                'total_qty': total_qty,
                'total_value': total_value,
                'skipped_line_count': len(errors),
            },
            'details': details,
            'by_product': product_rows,
            'by_customer': customer_rows,
            'by_delivery': delivery_rows,
            'errors': errors,
        }

    def action_open_sent_lines(self):
        self.ensure_one()
        lines, _state_by_line = self._sent_move_lines()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Sent SALESINFO lines'),
            'res_model': 'stock.move.line',
            'view_mode': 'tree',
            'views': [(
                self.env.ref('vat_management.view_stock_move_line_vat_sale_tree').id,
                'tree',
            )],
            'domain': [('id', 'in', lines.ids)],
            'target': 'current',
        }

    def action_open_sent_deliveries(self):
        self.ensure_one()
        lines, _state_by_line = self._sent_move_lines()
        picking_ids = lines.mapped('picking_id').ids
        return {
            'type': 'ir.actions.act_window',
            'name': _('Sent deliveries'),
            'res_model': 'stock.picking',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', picking_ids)],
            'context': {'search_default_vat_sale_sync_ok': 1},
            'target': 'current',
        }

    def action_print_xlsx(self):
        self.ensure_one()
        # No ``data=``: report_xlsx would JSON-encode it into the URL (?options=…).
        # Filters live on this transient record; download uses active_ids/docids only.
        return self.env.ref(
            'vat_management_report.action_vat_sales_sent_report_xlsx',
        ).report_action(self)
