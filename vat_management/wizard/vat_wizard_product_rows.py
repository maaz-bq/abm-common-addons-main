# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models

from odoo.exceptions import UserError

from .vat_data_send_wizard import VAT_STTS_FLAG


class VatDataSendWizard(models.TransientModel):
    _inherit = 'vat.data.send.wizard'

    def _vat_parse_number(self, value):
        try:
            return round(float(value or 0), 4)
        except (TypeError, ValueError):
            return 0.0

    def _prepare_product_row(self, product):
        if not self._vat_product_is_finished_goods(product):
            raise UserError(_(
                'Product %s is not tagged VAT finished goods and cannot be sent as PRODUCTINFO.'
            ) % product.display_name)
        tax = product.taxes_id[:1]
        return {
            'COMPANYINFOID': self._vat_company_info_id(product.company_id),
            'PRODUCT_CODE': self._product_vat_code(product),
            'PRODUCT_NAME': self._vat_text(product.name),
            'COMMERCIAL_CODE': self._vat_text(product.commercial_code),
            'COMMERCIAL_DESC': self._vat_text(product.commercial_desc),
            'PHS_CODE': self._vat_text(product.hs_code),
            'TARRIFTYPE': int(product.tariff_type or 0),
            'UNITID': self._unit_identifier_value(product.uom_id),
            'VAT_TYPE': int(product.vat_type or 0),
            'CARTONSIZE': self._vat_text(product.carton_size or '0'),
            'PRODUCT_VAT': self._vat_num(tax.amount if tax else 0.0),
            'ATV_PRCNT': self._vat_num(product.atv_percent),
            'SD_PRCNT': self._vat_num(product.sd_percent),
            'AIT_PRCNT': self._vat_num(product.ait_percent),
            'CD_PRCNT': self._vat_num(product.cd_percent),
            'RD_PRCNT': self._vat_num(product.rd_percent),
            'CFDUTIES_PRCNT': self._vat_num(product.cfd_percent),
            'SD_PRICE': self._vat_num(getattr(product, 'sd_price', 0.0)),
            'STTS_FLAG': VAT_STTS_FLAG,
        }

    def _prepare_raw_material_row(self, product):
        if not self._vat_product_is_raw_material(product):
            raise UserError(_(
                'Product %s is not tagged VAT raw material and cannot be sent as RAWMATERIALINFO.'
            ) % product.display_name)
        tax = product.taxes_id[:1]
        return self._compact_row({
            'COMPANYINFOID': self._vat_company_info_id(product.company_id),
            'MATERIAL_CODE': self._product_vat_code(product),
            'RAWMATERIAL_NAME': self._vat_text(product.name),
            'MHS_CODE': self._vat_text(product.hs_code),
            'COMMERCIAL_CODE': self._vat_text(product.commercial_code),
            'COMMERCIAL_DESC': self._vat_text(product.commercial_desc),
            'MATERIAL_STATUS': 1 if product.state == 'approve' else 0,
            'VAT_PRCNT': self._vat_num(tax.amount if tax else 0.0),
            'MAT_UNITID': self._unit_identifier_value(product.uom_id),
            'STTS_FLAG': VAT_STTS_FLAG,
        }, ('MATERIAL_CODE',))

    def _prepare_unit_row(self, uom):
        unit_code = self._vat_text(getattr(uom, 'unique_identifier', False))
        return {
            'UNITCODE': unit_code,
            'UNITNAME': self._vat_text(uom.name),
            'STTS_FLAG': VAT_STTS_FLAG,
        }
