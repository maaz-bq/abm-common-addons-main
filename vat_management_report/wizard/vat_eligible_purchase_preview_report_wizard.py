# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""PURCHASEINFO-shaped preview for ``vat_api_eligible`` receipts (on-demand XLSX)."""

from odoo import api, fields, models, _


class VatEligiblePurchasePreviewReportWizard(models.TransientModel):
    _name = 'vat.eligible.purchase.preview.report.wizard'
    _description = 'Eligible VAT Purchase Lines (PURCHASEINFO preview)'
    _inherit = 'vat.picking.report.domain.mixin'

    _PO_VAT_DETAIL_FIELDS = (
        ('amtexamvat', 'AMTEXAMVAT'),
        ('atv_value', 'ATV_VALUE'),
        ('vat_amt', 'VAT_AMT'),
        ('sd_value', 'SD_VALUE'),
        ('ait_value', 'AIT_VALUE'),
        ('cd_value', 'CD_VALUE'),
        ('rd_value', 'RD_VALUE'),
        ('cfduties', 'CFDUTIES'),
    )

    @api.model
    def _po_vat_detail_missing_labels(self, po):
        """PO Vat Details floats considered missing when zero (not entered)."""
        if not po:
            return [label for _field, label in self._PO_VAT_DETAIL_FIELDS]
        missing = []
        po = po.sudo()
        for field_name, label in self._PO_VAT_DETAIL_FIELDS:
            if field_name not in po._fields:
                missing.append(label)
                continue
            if float(po[field_name] or 0.0) == 0.0:
                missing.append(label)
        return missing

    @api.model
    def _purchase_row_correction_issues(self, product, po, partner, send_wizard):
        issues = []
        if not product or not product.supplier_taxes_id:
            issues.append(_('Missing vendor tax'))
        if product and not send_wizard._vat_product_is_finished_goods(product):
            issues.append(_('Product not FG-tagged'))
        for label in self._po_vat_detail_missing_labels(po):
            issues.append(_('Missing PO %s') % label)
        commercial = partner.commercial_partner_id if partner else partner
        if not commercial or getattr(commercial, 'state', None) != 'approved':
            issues.append(_('Vendor not approved'))
        return issues

    def _picking_domain(self):
        self.ensure_one()
        return self._purchase_receipt_done_domain() + [
            ('vat_api_eligible', '=', True),
        ]

    def _build_detail_rows(self, pickings, send_wizard, fg_only=True):
        """One row per (CHALLAN_BENO, ITEM_CODE), same grain as PURCHASEINFO POST."""
        details = []
        MoveLine = self.env['stock.move.line']
        for picking in pickings.sorted(key=lambda p: (p.date_done or '', p.name or '')):
            lines = picking.move_line_ids.filtered(
                lambda line: line.qty_done > 0 and line.product_id
            )
            if fg_only:
                lines = lines.filtered(
                    lambda line: send_wizard._vat_product_is_finished_goods(line.product_id)
                )
            if not lines:
                continue
            groups = {}
            for line in lines.sorted(key=lambda record: record.id):
                code = self._product_code(line.product_id, send_wizard)
                if not code:
                    continue
                key = (picking.id, code)
                groups.setdefault(key, MoveLine)
                groups[key] |= line
            po = picking.purchase_id
            partner = po.partner_id if po else picking.partner_id
            for group_lines in groups.values():
                rep = group_lines.sorted(key=lambda line: line.id)[0]
                product = rep.product_id
                qty = sum(group_lines.mapped('qty_done'))
                po_line = rep.move_id.purchase_line_id
                unit_price = float(po_line.price_unit) if po_line else 0.0
                vat_rate = send_wizard._vat_supplier_vat_rate(product)
                vat_rate = float(vat_rate) if vat_rate is not None else 0.0
                is_fg = send_wizard._vat_product_is_finished_goods(product)
                correction_issues = self._purchase_row_correction_issues(
                    product, po, partner, send_wizard,
                )
                details.append({
                    'challan_beno': picking.name or '',
                    'receive_date': fields.Datetime.to_string(picking.date_done)
                    if picking.date_done else '',
                    'pono': po.name if po else '',
                    'product_code': self._product_code(product, send_wizard),
                    'product_name': product.display_name or '',
                    'vendor_tax': self._vendor_tax_label(product),
                    'quantity': qty,
                    'unit_price': unit_price,
                    'vat_rate': vat_rate,
                    'total': qty * unit_price,
                    'amtexamvat': float(po.sudo().amtexamvat) if po else 0.0,
                    'atv_value': float(po.sudo().atv_value) if po else 0.0,
                    'vat_amt': float(po.sudo().vat_amt) if po else 0.0,
                    'sd_value': float(po.sudo().sd_value) if po else 0.0,
                    'ait_value': float(po.sudo().ait_value) if po else 0.0,
                    'cd_value': float(po.sudo().cd_value) if po else 0.0,
                    'rd_value': float(po.sudo().rd_value) if po else 0.0,
                    'cfduties': float(po.sudo().cfduties) if po else 0.0,
                    'is_fg': is_fg,
                    'api_eligible': bool(picking.vat_api_eligible),
                    'api_sent': bool(picking.vat_api_sent),
                    'partner_name': partner.name if partner else '',
                    'partner_state': self._partner_approve_state_label(partner),
                    'supplier_sync_ok': bool(
                        getattr(partner, 'supplier_sync_ok', False)
                    ) if partner else False,
                    'company_name': (
                        picking.company_id.display_name if picking.company_id else ''
                    ),
                    'correction_issues': correction_issues,
                })
        return details

    @api.model
    def _overview_from_details(self, details):
        picking_names = {line['challan_beno'] for line in details if line['challan_beno']}
        product_codes = {line['product_code'] for line in details if line['product_code']}
        return {
            'row_count': len(details),
            'receipt_count': len(picking_names),
            'product_count': len(product_codes),
            'total_qty': sum(line['quantity'] for line in details),
            'total_amount': sum(line['total'] for line in details),
        }

    def build_report_payload(self):
        self.ensure_one()
        pickings = self.env['stock.picking'].search(self._picking_domain())
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'purchase'})
        all_rows = self._build_detail_rows(pickings, send_wizard, fg_only=False)
        details = [row for row in all_rows if row.get('is_fg')]
        need_correction = [row for row in all_rows if row.get('correction_issues')]
        meta = self._payload_meta()
        correction_overview = self._overview_from_details(need_correction)
        return {
            **meta,
            'overview': self._overview_from_details(details),
            'details': details,
            'need_correction': need_correction,
            'need_correction_overview': correction_overview,
        }

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_eligible_purchase_preview_xlsx',
        ).report_action(self)
