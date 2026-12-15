# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models

from .vat_data_send_wizard import VAT_STTS_FLAG


class VatDataSendWizard(models.TransientModel):
    _inherit = 'vat.data.send.wizard'

    def _vat_partner_contact_name(self, partner):
        if not partner:
            return ''
        child = partner.child_ids.filtered(lambda c: c.active).sorted(key=lambda c: c.id)
        if child:
            return child[0].name or partner.name or ''
        return partner.name or ''

    def _vat_join_address(self, partner):
        values = [partner.street, partner.street2]
        parts = [value for value in values if value]
        return ', '.join(parts)

    def _vat_partner_type_id(self, value):
        mapping = {
            'retail': 1,
            'distributor': 2,
            'corporate': 3,
            'vendor': 4,
            'special': 5,
            'e_commerce': 6,
            'service': 7,
            'employee': 8,
        }
        if value in mapping:
            return mapping[value]
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    def _prepare_customer_row(self, partner):
        return {
            'COMPANYINFOID': self._vat_company_info_id(partner.company_id),
            'CUSTOMERCODE': self._vat_text(partner.partner_code),
            'CUSTOMERNAME': self._vat_text(partner.name),
            'CONTACTPERSON': self._vat_partner_contact_name(partner),
            'CUST_ADDRESS': self._vat_join_address(partner),
            'CUST_CITY': self._vat_text(partner.city),
            'CUST_PHONE': self._vat_text(partner.phone),
            'CUSTOMER_STATUS': 1 if partner.state == 'approved' else 0,
            'CUST_VATREGNO': self._vat_text(partner.vat),
            'CUST_MOBILENO': self._vat_text(partner.mobile),
            'PARTYTYPEID': self._vat_partner_type_id(partner.mobile_customer_type),
            'STTS_FLAG': VAT_STTS_FLAG,
        }

    def _prepare_supplier_row(self, partner):
        return {
            'COMPANYINFOID': self._vat_company_info_id(partner.company_id),
            'SUPPLIER_CODE': self._vat_text(partner.partner_code or partner.vendor_code),
            'SUPPLIER_NAME': self._vat_text(partner.name),
            'SUPPLIER_ADDRESS': self._vat_join_address(partner),
            'CONTACT_PERSON': self._vat_partner_contact_name(partner),
            'CONTACTNO': self._vat_text(partner.phone or partner.mobile),
            'VAT_REGNO': self._vat_text(partner.vat),
            'STTS_FLAG': VAT_STTS_FLAG,
        }
