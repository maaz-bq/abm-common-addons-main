# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Purchase receipt pool (all done-domain lines) vs VAT-eligible markings."""

from odoo import models, _


class VatPurchaseEligibilityReconcileReportWizard(models.TransientModel):
    _name = 'vat.purchase.eligibility.reconcile.report.wizard'
    _inherit = 'vat.eligible.purchase.preview.report.wizard'
    _description = 'VAT purchase pool vs marked eligible'

    def _pool_picking_domain(self):
        """All done purchase receipts in period (eligible flag not required)."""
        self.ensure_one()
        return self._purchase_receipt_done_domain()

    def build_report_payload(self):
        self.ensure_one()
        eligible = super().build_report_payload()
        pickings = self.env['stock.picking'].search(self._pool_picking_domain())
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'purchase'})
        # Pool: every qty line on the done purchase domain (not FG-only).
        pool_details = self._build_detail_rows(pickings, send_wizard, fg_only=False)
        pool_overview = self._overview_from_details(pool_details)
        return {
            'date_from': eligible['date_from'],
            'date_to': eligible['date_to'],
            'generated_at': eligible['generated_at'],
            'company_name': eligible['company_name'],
            'eligible': eligible,
            'pool': {
                'overview': pool_overview,
                'details': pool_details,
            },
            'comparison': {
                'pool': pool_overview,
                'eligible': eligible['overview'],
            },
        }

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_purchase_eligibility_reconcile_xlsx',
        ).report_action(self)
