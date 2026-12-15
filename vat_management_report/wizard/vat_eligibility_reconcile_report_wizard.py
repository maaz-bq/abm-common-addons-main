# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""FG delivery pool vs VAT-eligible markings (reconcile caps / re-evaluate)."""

from odoo import api, fields, models


class VatEligibilityReconcileReportWizard(models.TransientModel):
    _name = 'vat.eligibility.reconcile.report.wizard'
    _inherit = 'vat.eligible.sale.preview.report.wizard'
    _description = 'VAT FG pool vs marked eligible (pool comparison XLSX)'

    def _fg_pool_picking_domain(self):
        """Done outgoing FG deliveries in the period (eligible flag not required)."""
        self.ensure_one()
        date_start, date_end = self._datetime_range()
        domain = [
            ('state', '=', 'done'),
            ('picking_type_id.code', '=', 'outgoing'),
            ('date_done', '>=', fields.Datetime.to_string(date_start)),
            ('date_done', '<=', fields.Datetime.to_string(date_end)),
            (
                'move_line_ids.product_id.product_tmpl_id.product_tags_ids.vat_finished_goods',
                '=',
                True,
            ),
            ('move_line_ids.qty_done', '>', 0),
        ]
        domain.append(('company_id', '=', self.env.company.id))
        return domain

    @api.model
    def _overview_from_details(self, details):
        picking_names = {line['orderno'] for line in details if line['orderno']}
        product_codes = {line['product_code'] for line in details if line['product_code']}
        return {
            'row_count': len(details),
            'delivery_count': len(picking_names),
            'product_count': len(product_codes),
            'total_qty': sum(line['quantity'] for line in details),
            'total_amount': sum(line['total'] for line in details),
        }

    def build_report_payload(self):
        self.ensure_one()
        eligible = super().build_report_payload()
        pickings = self.env['stock.picking'].search(self._fg_pool_picking_domain())
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        type_labels = self._mobile_customer_type_labels()
        pool_details = self._build_detail_rows(pickings, send_wizard, type_labels)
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
            'vat_management_report.action_vat_eligibility_reconcile_xlsx',
        ).report_action(self)