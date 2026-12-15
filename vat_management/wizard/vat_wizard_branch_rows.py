# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models

from .vat_data_send_wizard import VAT_STTS_FLAG


class VatDataSendWizard(models.TransientModel):
    _inherit = 'vat.data.send.wizard'

    def _vat_branch_contact_name(self, location):
        manager = location.store_manager_id
        if manager:
            return self._vat_text(manager.name)
        return ''

    def _vat_branch_area_code(self, location):
        zone = location.store_zone_id
        if zone and zone.code:
            return self._vat_text(zone.code)
        return ''

    def _prepare_branch_row(self, location):
        return {
            'COMPANYINFOID': self._vat_company_info_id(location.company_id),
            'BRANCH_CODE': self._vat_text(location.store_no),
            'BRANCH_NAME': self._vat_text(location.name),
            'BRANCH_ADDRESS': self._vat_text(location.store_address),
            'VATREGNO': self._vat_text(location.vat_reg),
            'CONTACTPERSON': self._vat_branch_contact_name(location),
            'EMAILADDRESS': self._vat_text(location.email),
            'BRANCH_PHONE': self._vat_text(location.mobile or location.phone),
            'AREA_CODE': self._vat_branch_area_code(location),
            'STTS_FLAG': VAT_STTS_FLAG,
        }
