# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""SALESINFO-shaped preview for ``vat_api_eligible`` deliveries (on-demand XLSX)."""

from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class VatEligibleSalePreviewReportWizard(models.TransientModel):
    _name = 'vat.eligible.sale.preview.report.wizard'
    _description = 'Eligible VAT Sale Lines (SALESINFO preview)'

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

    def _picking_domain(self):
        self.ensure_one()
        date_start, date_end = self._datetime_range()
        domain = [
            ('vat_api_eligible', '=', True),
            ('state', '=', 'done'),
            ('picking_type_id.code', '=', 'outgoing'),
            ('date_done', '>=', fields.Datetime.to_string(date_start)),
            ('date_done', '<=', fields.Datetime.to_string(date_end)),
        ]
        domain.append(('company_id', '=', self.env.company.id))
        return domain

    def _build_detail_rows(self, pickings, send_wizard, type_labels):
        """One row per (ORDERNO, PRODUCT_CODE), same grain as SALESINFO POST."""
        details = []
        MoveLine = self.env['stock.move.line']
        for picking in pickings.sorted(key=lambda p: (p.date_done or '', p.name or '')):
            lines = picking.move_line_ids.filtered(
                lambda line: (
                    line.qty_done > 0
                    and line.product_id
                    and send_wizard._vat_product_is_finished_goods(line.product_id)
                )
            )
            if not lines:
                continue
            groups = {}
            for line in lines.sorted(key=lambda record: record.id):
                code = send_wizard._vat_sale_product_code_key(line)
                if not code:
                    continue
                key = (picking.id, code)
                groups.setdefault(key, MoveLine)
                groups[key] |= line
            for group_lines in groups.values():
                rep = group_lines.sorted(key=lambda line: line.id)[0]
                product = rep.product_id
                qty = sum(group_lines.mapped('qty_done'))
                list_price = float(send_wizard._vat_sale_unit_price(product))
                vat_rate = send_wizard._vat_product_vat_rate(product)
                vat_rate = float(vat_rate) if vat_rate is not None else 0.0
                partner = picking.partner_id
                commercial = partner.commercial_partner_id if partner else partner
                mct = commercial.mobile_customer_type if commercial else False
                details.append({
                    'orderno': picking.name or '',
                    'delivery_date': fields.Datetime.to_string(picking.date_done)
                    if picking.date_done else '',
                    'product_code': send_wizard._vat_sale_product_code_key(rep),
                    'product_name': product.display_name or '',
                    'quantity': qty,
                    'list_price': list_price,
                    'vat_rate': vat_rate,
                    'total': qty * list_price,
                    'api_eligible': bool(picking.vat_api_eligible),
                    'api_sent': bool(picking.vat_api_sent),
                    'partner_name': partner.name if partner else '',
                    'mobile_customer_type': type_labels.get(mct, mct or ''),
                    'company_name': picking.company_id.display_name if picking.company_id else '',
                })
        return details

    def build_report_payload(self):
        self.ensure_one()
        pickings = self.env['stock.picking'].search(self._picking_domain())
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        type_labels = self._mobile_customer_type_labels()
        details = self._build_detail_rows(pickings, send_wizard, type_labels)
        total_qty = sum(line['quantity'] for line in details)
        total_amount = sum(line['total'] for line in details)
        picking_names = {line['orderno'] for line in details if line['orderno']}
        product_codes = {line['product_code'] for line in details if line['product_code']}
        return {
            'date_from': fields.Date.to_string(self.date_from),
            'date_to': fields.Date.to_string(self.date_to),
            'generated_at': fields.Datetime.to_string(
                fields.Datetime.context_timestamp(self, fields.Datetime.now()),
            ),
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

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_eligible_sale_preview_xlsx',
        ).report_action(self)
