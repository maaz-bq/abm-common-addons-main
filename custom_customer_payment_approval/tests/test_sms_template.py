# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon


@tagged('post_install', '-at_install')
class TestCustomerPaymentApprovalSmsTemplate(CustomerPaymentApprovalCommon):

    def test_default_templates_have_stable_codes(self):
        submitted = self.env.ref(
            'custom_customer_payment_approval.sms_template_payment_submitted'
        )
        self.assertEqual(submitted.cpa_template_code, 'payment_submitted')
        self.assertTrue(submitted.cpa_sms_enabled)

    def test_get_template_by_code(self):
        template = self.env['account.payment']._get_cpa_sms_template(
            'payment_submitted',
        )
        self.assertTrue(template)
        self.assertEqual(template.cpa_template_code, 'payment_submitted')

    def test_sms_skipped_when_template_disabled(self):
        payment = self._create_collection_payment()
        template = self.env.ref(
            'custom_customer_payment_approval.sms_template_payment_submitted'
        )
        template.sudo().write({'cpa_sms_enabled': False})
        sms_api = self.env['sms.api']
        with patch.object(
            type(sms_api), 'custom_send_ssl_sms_api', autospec=True,
        ) as mock_send:
            payment._send_approval_sms_from_template('payment_submitted')
        mock_send.assert_not_called()
        bodies = ' '.join(payment.message_ids.mapped('body'))
        self.assertIn('turned off', bodies.lower())

    def test_z_sms_sent_after_template_recreated_with_code(self):
        payment = self._create_collection_payment()
        old = self.env.ref(
            'custom_customer_payment_approval.sms_template_payment_submitted'
        )
        body_text = old.body
        old.sudo().unlink()
        self.env['sms.template'].sudo().create({
            'name': 'CPA: Payment Submitted (recreated)',
            'model_id': self.env.ref('account.model_account_payment').id,
            'cpa_template_code': 'payment_submitted',
            'cpa_sms_enabled': True,
            'body': body_text,
        })
        sms_api = self.env['sms.api']
        with patch.object(
            type(sms_api), 'custom_send_ssl_sms_api', autospec=True,
        ) as mock_send:
            payment._send_approval_sms_from_template('payment_submitted')
        mock_send.assert_called_once()

    def test_render_submitted_template(self):
        payment = self._create_collection_payment(retailer_name='Retailer Shop')
        template = self.env.ref(
            'custom_customer_payment_approval.sms_template_payment_submitted'
        )
        bodies = template._get_translated_bodies([payment.id])
        body = bodies.get(payment.id)
        self.assertIn('Retailer Shop', body)
        self.assertIn('awaiting approval', body)

    def test_render_approved_template_includes_remaining_balance(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'remaining_balance_after_approval': 7500.0})
        template = self.env.ref(
            'custom_customer_payment_approval.sms_template_payment_approved'
        )
        bodies = template._get_translated_bodies([payment.id])
        body = bodies.get(payment.id)
        self.assertIn('7500.0', body)

    def test_render_rejected_template(self):
        payment = self._create_collection_payment()
        template = self.env.ref(
            'custom_customer_payment_approval.sms_template_payment_rejected'
        )
        bodies = template._get_translated_bodies([payment.id])
        body = bodies.get(payment.id)
        self.assertIn('could not be approved', body)
