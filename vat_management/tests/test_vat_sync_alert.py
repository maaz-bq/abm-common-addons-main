# -*- coding: utf-8 -*-
import base64
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSyncAlert(TransactionCase):

    def setUp(self):
        super(TestVatSyncAlert, self).setUp()
        self.Rule = self.env['vat.alert.rule']
        self.Mailer = self.env['vat.alert.mailer']
        self.Rule.search([]).write({'active': False})
        self.rule = self.Rule.create({
            'name': 'Test API validation',
            'category': 'API_VALIDATION',
            'severity': 'ERROR',
            'email_addresses': 'test-vat@example.com',
            'mode': 'immediate',
        })

    def test_emails_for_category(self):
        emails = self.Rule.emails_for_category('API_VALIDATION')
        self.assertIn('test-vat@example.com', emails)

    def test_send_category_alert_creates_mail(self):
        Mail = self.env['mail.mail'].sudo()
        before_ids = set(Mail.search([]).ids)
        with patch.object(type(Mail), 'send', lambda self: None):
            ok = self.Mailer.send_category_alert(
                'API_VALIDATION',
                '[VAT] test',
                'body text',
            )
        self.assertTrue(ok)
        new_mails = Mail.search([('id', 'not in', list(before_ids))])
        self.assertEqual(len(new_mails), 1)
        self.assertIn('test-vat@example.com', new_mails.email_to)
        log = self.env['vat.alert.log'].search([('category', '=', 'API_VALIDATION')], limit=1)
        self.assertTrue(log)

    def test_notify_drain_blocked(self):
        gate = self.env['vat.sync.gate']._gate_for('unit')
        gate.action_block('API_VALIDATION', 'validation failed', request_id='req-99')
        run = self.env['vat.sync.drain.run'].create({
            'target': 'unit',
            'state': 'blocked',
            'held_count': 2,
            'gate_id': gate.id,
        })
        self.env['vat.sync.failure.line'].create({
            'drain_run_id': run.id,
            'identifier': '10001',
            'error_code': 'H-KEY',
            'reason': 'missing key',
            'target': 'unit',
        })
        run._attach_failure_csv()
        with patch.object(type(self.env['mail.mail']), 'send', lambda self: None):
            ok = self.Mailer.notify_drain_outcome(run, gate=gate)
        self.assertTrue(ok)
        line = run.failure_line_ids[0]
        self.assertEqual(line.sent_to_email, 'yes')
        self.assertIn('test-vat@example.com', line.email_recipients or '')

    def test_missing_reference_csv_names_the_customer_code(self):
        run = self.env['vat.sync.drain.run'].create({
            'target': 'sale',
            'state': 'blocked',
        })
        state = self.env['vat.sync.state'].create({
            'target': 'sale',
            'res_model': 'stock.move.line',
            'res_id': 999999001,
            'record_name': 'INV/2025/165',
            'status': 'pending',
        })
        run._log_missing_references(
            self.env['vat.sync.failure.line'],
            state,
            [{'INVOICE_NO': 'INV/2025/165', 'CUSTOMER_CODE': 'D0005068'}],
            {
                'missing': [{
                    'rule': 'R-03',
                    'field': 'CUSTOMER_CODE',
                    'value': 'D0005068',
                    'referencesTable': 'CUSTOMERINFO',
                    'referencesField': 'CUSTOMERCODE',
                    'rowIndexes': [0],
                }],
            },
            1,
            'req-missing',
            'A referenced record does not exist',
        )
        run._attach_failure_csv()
        text = base64.b64decode(run.failure_csv).decode('utf-8')
        self.assertIn('D0005068', text)
        self.assertIn('R-03', text)
        self.assertIn('CUSTOMERINFO.CUSTOMERCODE', text)
        self.assertIn('INV/2025/165', text)
