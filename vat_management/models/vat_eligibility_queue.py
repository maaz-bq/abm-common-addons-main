# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models

from .stock_picking import VAT_ELIGIBILITY_CHANNEL


class VatEligibilityQueue(models.AbstractModel):
    _name = 'vat.eligibility.queue'
    _description = 'Enqueue heavy VAT eligibility re-evaluations'

    def enqueue_scoped(self, company, date_start, date_end):
        """Return a queue job; does not block the UI."""
        company.ensure_one()
        self.env['stock.picking'].sudo().with_delay(
            channel=VAT_ELIGIBILITY_CHANNEL,
            description='VAT eligibility re-evaluate %s (%s–%s)' % (
                company.display_name, date_start, date_end,
            ),
            identity_key='vat-eligibility-scoped-%s-%s-%s' % (
                company.id, date_start, date_end,
            ),
        )._vat_job_evaluate_scoped(
            company.id,
            fields.Date.to_string(date_start),
            fields.Date.to_string(date_end),
        )
