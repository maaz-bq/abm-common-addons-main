# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo.tests.common import TransactionCase


class TestVatEligibilityReconcileReport(TransactionCase):

    def test_payload_has_pool_and_eligible_overviews(self):
        wizard = self.env['vat.eligibility.reconcile.report.wizard'].create({})
        payload = wizard.build_report_payload()
        self.assertIn('eligible', payload)
        self.assertIn('pool', payload)
        self.assertIn('comparison', payload)
        for key in ('delivery_count', 'product_count', 'total_qty', 'total_amount'):
            self.assertIn(key, payload['pool']['overview'])
            self.assertIn(key, payload['eligible']['overview'])