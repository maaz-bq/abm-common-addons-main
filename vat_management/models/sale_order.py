# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

VAT_SALES_TYPE_BACKFILL_PARAM = (
    'vat_management.sale_order_vat_sales_type_backfill_done'
)

VAT_SALES_TYPE_SELECTION = [
    ('1', 'Zero Rated Product/Service (Direct Export)'),
    ('2', 'Zero Rated Product/Service (Deemed Export)'),
    ('3', 'Exempted Product/Service'),
    ('4', 'Standard Rated Product/Service'),
    ('5', 'Maximum Retail Price Based Product'),
    ('6', 'Specific Vat-Rated Product/Service'),
    ('8', 'Retail/Wholesale and Trade Based Supply'),
]


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Sales VAT eligibility is on outgoing stock.picking (done deliveries), not sale.order.
    vat_sales_type_id = fields.Selection(
        selection=VAT_SALES_TYPE_SELECTION,
        string='VAT Sales Type',
        default='4',
        copy=False,
        help='SALES_TYPEID sent to the VAT API for deliveries linked to this order.',
    )

    @api.model
    def _backfill_vat_sales_type_id(self):
        """One-shot: set Standard Rated (4) on sale orders with no sales type."""
        icp = self.env['ir.config_parameter'].sudo()
        if icp.get_param(VAT_SALES_TYPE_BACKFILL_PARAM):
            return
        self.env.cr.execute(
            """
            UPDATE sale_order
               SET vat_sales_type_id = '4'
             WHERE vat_sales_type_id IS NULL
                OR btrim(vat_sales_type_id::text) = ''
            """
        )
        updated = self.env.cr.rowcount
        icp.set_param(VAT_SALES_TYPE_BACKFILL_PARAM, '1')
        _logger.info(
            'VAT sale order SALES_TYPEID backfill: set 4 on %s row(s).',
            updated,
        )
