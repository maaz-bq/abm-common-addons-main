# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, models
from odoo.exceptions import UserError

from .vat_data_send_wizard import VAT_STTS_FLAG


class VatDataSendWizard(models.TransientModel):
    _inherit = 'vat.data.send.wizard'

    def _prepare_opening_stock_row(self, line):
        if not self._vat_product_is_finished_goods(line.product_id):
            raise UserError(_(
                'Opening stock line for %s cannot be sent to VAT: product %s is not '
                'tagged VAT finished goods.'
            ) % (line.inventory_id.name or line.inventory_id.id, line.product_id.display_name))
        inventory = line.inventory_id
        return self._compact_row({
            'OPENINGINFOID': line.id,
            'COMPANYINFOID': self._vat_company_info_id(inventory.company_id),
            'OPENING_TYPE': 1,
            'OPENING_NO': self._vat_text(inventory.name),
            'OPENING_DATE': self._vat_date(inventory.date),
            'ITEM_CODE': self._product_vat_code(line.product_id),
            'ITEM_QTY': self._vat_num(line.product_qty),
            'UNIT_PRICE': self._vat_num(line.product_id.standard_price),
            'STTS_FLAG': VAT_STTS_FLAG,
        }, ('OPENINGINFOID', 'COMPANYINFOID', 'OPENING_TYPE'))

    def _prepare_wastage_row(self, scrap):
        if not self._vat_product_is_finished_goods(scrap.product_id):
            raise UserError(_(
                'Wastage %s cannot be sent to VAT: product %s is not tagged '
                'VAT finished goods.'
            ) % (scrap.name or scrap.id, scrap.product_id.display_name))
        return self._compact_row({
            'COMPANYINFOID': self._vat_company_info_id(scrap.company_id),
            'WASTAGE_TYPE': 1,
            'ENTRY_DATE': self._vat_date(scrap.date_done),
            'WASTAGE_GRNNO': self._vat_text(scrap.name),
            'ITEM_CODE': self._product_vat_code(scrap.product_id),
            'QUANTITY': self._vat_num(scrap.scrap_qty),
            'UNIT_PRICE': self._vat_num(scrap.product_id.standard_price),
            'STTS_FLAG': VAT_STTS_FLAG,
        }, ('WASTAGE_GRNNO', 'ITEM_CODE'))
