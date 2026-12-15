# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'sale_reports')
class TestProjectCostSummaryReportWizard(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Wizard = self.env['project.cost.summary.report.wizard']

    def test_date_constraint(self):
        with self.assertRaises(ValidationError):
            self.Wizard.create({
                'start_date': '2026-02-01',
                'end_date': '2026-01-01',
            })

    def test_build_report_rows_structure(self):
        wizard = self.Wizard.create({
            'start_date': '2026-01-01',
            'end_date': '2026-12-31',
        })
        report = wizard._build_report_rows()
        self.assertIn('rows', report)
        self.assertIn('src_loc_name', report)
        self.assertIn('dest_loc_name', report)
        for row in report['rows']:
            for key in ('location_name', 'material_cost', 'labour', 'other_cost',
                        'overhead', 'tax', 'vat', 'grand_total'):
                self.assertIn(key, row)
            expected_total = (
                row['material_cost'] + row['labour'] + row['other_cost']
                + row['overhead'] + row['tax'] + row['vat']
            )
            self.assertAlmostEqual(row['grand_total'], expected_total, places=2)

    def test_download_excel_action(self):
        wizard = self.Wizard.create({
            'start_date': '2026-01-01',
            'end_date': '2026-12-31',
        })
        action = wizard.download_excel()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertTrue(wizard.file_data)
        self.assertIn('Project Cost Report Summary', action['url'])
