# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Suppliers used on done purchase receipts in the selected period."""

from odoo import fields, models, _


class VatSuppliersOnPurchaseReceiptReportWizard(models.TransientModel):
    _name = 'vat.suppliers.on.purchase.receipt.report.wizard'
    _description = 'Suppliers on purchase receipts'
    _inherit = 'vat.picking.report.domain.mixin'

    def build_report_payload(self):
        self.ensure_one()
        pickings = self.env['stock.picking'].search(
            self._purchase_receipt_done_domain(),
            order='date_done, name',
        )
        details = []
        partner_ids = set()
        for picking in pickings:
            po = picking.purchase_id
            partner = po.partner_id if po else picking.partner_id
            if not partner:
                continue
            commercial = partner.commercial_partner_id or partner
            partner_ids.add(commercial.id)
            details.append({
                'partner_id': commercial.id,
                'partner_name': commercial.display_name or '',
                'partner_ref': commercial.ref or '',
                'partner_state': self._partner_approve_state_label(commercial),
                'supplier_sync_ok': bool(
                    getattr(commercial, 'supplier_sync_ok', False)
                ),
                'receipt_name': picking.name or '',
                'receive_date': fields.Datetime.to_string(picking.date_done)
                if picking.date_done else '',
                'pono': po.name if po else '',
                'api_eligible': bool(picking.vat_api_eligible),
                'api_sent': bool(picking.vat_api_sent),
                'company_name': (
                    picking.company_id.display_name if picking.company_id else ''
                ),
            })
        meta = self._payload_meta()
        return {
            **meta,
            'overview': {
                'row_count': len(details),
                'supplier_count': len(partner_ids),
                'receipt_count': len(pickings),
                'eligible_receipt_count': len(
                    pickings.filtered('vat_api_eligible')
                ),
                'sent_receipt_count': len(pickings.filtered('vat_api_sent')),
            },
            'details': details,
        }

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_suppliers_on_purchase_receipt_xlsx',
        ).report_action(self)
