# -*- coding: utf-8 -*-
import base64
import uuid
from unittest.mock import patch

from odoo.tests.common import SavepointCase


class CustomerPaymentApprovalCommon(SavepointCase):

    PATCH_SMS = (
        'odoo.addons.custom_customer_payment_approval.models.account_payment.'
        'AccountPaymentApproval._send_approval_sms_from_template'
    )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Payment = cls.env['account.payment']
        cls.Attachment = cls.env['ir.attachment']
        cls.suffix = uuid.uuid4().hex[:8]

        cls.user_so = cls._make_user(
            'cpa_so',
            ['custom_customer_payment_approval.group_payment_approval_sales_officer'],
        )
        cls.user_other_so = cls._make_user(
            'cpa_so2',
            ['custom_customer_payment_approval.group_payment_approval_sales_officer'],
        )
        cls.user_team = cls._make_user(
            'cpa_team',
            ['custom_customer_payment_approval.group_payment_approval_accounts_team'],
        )
        cls.user_manager = cls._make_user(
            'cpa_mgr',
            ['custom_customer_payment_approval.group_payment_approval_accounts_manager'],
        )
        cls.user_support = cls._make_user(
            'cpa_support',
            [
                'custom_customer_payment_approval.group_payment_approval_support',
                'account.group_account_invoice',
            ],
        )

        cls.partner = cls._create_partner(
            'CPA Test Customer %s' % cls.suffix,
            mobile='01712345678',
        )
        cls.partner_no_mobile = cls._create_partner(
            'CPA No Mobile %s' % cls.suffix,
            mobile=False,
        )
        cls.journal = cls._get_or_create_journal()

    @classmethod
    def _make_user(cls, login_suffix, group_xmlids):
        group_ids = [cls.env.ref(xmlid).id for xmlid in group_xmlids]
        return cls.env['res.users'].sudo().with_context(
            no_reset_password=True,
        ).create({
            'name': 'CPA %s %s' % (login_suffix, cls.suffix),
            'login': 'cpa_%s_%s' % (login_suffix, cls.suffix),
            'email': 'cpa_%s_%s@test.invalid' % (login_suffix, cls.suffix),
            'groups_id': [(6, 0, group_ids + [cls.env.ref('base.group_user').id])],
        })

    @classmethod
    def _create_partner(cls, name, mobile):
        partner = cls.env['res.partner'].sudo().create({
            'name': name,
            'customer_rank': 1,
            'mobile': mobile or False,
        })
        advance = cls.env['account.account'].sudo().search([
            ('internal_type', '=', 'receivable'),
            ('company_id', '=', cls.env.company.id),
        ], limit=1)
        if hasattr(partner, 'customer_advance_account_id') and advance:
            partner.sudo().write({'customer_advance_account_id': advance.id})
        if hasattr(partner, 'receive_customer_payment_sms'):
            partner.sudo().write({'receive_customer_payment_sms': True})
        return partner

    @classmethod
    def _get_or_create_journal(cls):
        journal = cls.env['account.journal'].sudo().search([
            ('type', 'in', ('bank', 'cash')),
            ('company_id', '=', cls.env.company.id),
        ], limit=1)
        if not journal:
            journal = cls.env['account.journal'].sudo().create({
                'name': 'CPA Test Bank %s' % cls.suffix,
                'type': 'bank',
                'code': 'CPAB%s' % cls.suffix[:4].upper(),
                'company_id': cls.env.company.id,
            })
        if not journal.inbound_payment_method_ids:
            manual = cls.env['account.payment.method'].search([
                ('payment_type', '=', 'inbound'),
                ('code', '=', 'manual'),
            ], limit=1)
            if manual:
                journal.sudo().write({
                    'inbound_payment_method_ids': [(4, manual.id)],
                })
        return journal

    @classmethod
    def _create_vendor(cls, name=None):
        vendor = cls.env['res.partner'].sudo().create({
            'name': name or 'CPA Test Vendor %s' % cls.suffix,
            'supplier_rank': 1,
        })
        advance = cls.env['account.account'].sudo().search([
            ('internal_type', '=', 'payable'),
            ('company_id', '=', cls.env.company.id),
        ], limit=1)
        if hasattr(vendor, 'vendor_advance_account_id') and advance:
            vendor.sudo().write({'vendor_advance_account_id': advance.id})
        return vendor

    @classmethod
    def _income_account(cls):
        return cls.env['account.account'].sudo().search([
            ('internal_type', '=', 'other'),
            ('deprecated', '=', False),
            ('company_id', '=', cls.env.company.id),
        ], limit=1)

    @classmethod
    def _create_posted_invoice(cls, partner, move_type='out_invoice', amount=5000.0):
        account = cls._income_account()
        move = cls.env['account.move'].sudo().with_context(
            default_type=move_type,
        ).create({
            'type': move_type,
            'partner_id': partner.id,
            'invoice_date': '2026-08-01',
            'invoice_line_ids': [(0, 0, {
                'name': 'CPA test line',
                'quantity': 1,
                'price_unit': amount,
                'account_id': account.id,
            })],
        })
        move.sudo().post()
        return move

    @classmethod
    def _payment_method(cls, payment_type='inbound'):
        field = '%s_payment_method_ids' % payment_type
        method = getattr(cls.journal, field)[:1]
        if not method:
            method = cls.env['account.payment.method'].sudo().search([
                ('payment_type', '=', payment_type),
                ('code', '=', 'manual'),
            ], limit=1)
            if method:
                cls.journal.sudo().write({field: [(4, method.id)]})
        return method

    @classmethod
    def _create_attachment(cls, name='test.jpg'):
        return cls.Attachment.sudo().create({
            'name': name,
            'type': 'binary',
            'datas': base64.b64encode(b'demo-image-content'),
            'mimetype': 'image/jpeg',
        })

    def _payment_as_user(self, user):
        return self.env(user=user.id)['account.payment']

    def _create_collection_payment(self, user=None, **vals):
        creator = self._payment_as_user(user or self.user_so)
        method = self.journal.inbound_payment_method_ids[:1]
        partner = vals.get('partner_id', self.partner)
        if hasattr(partner, 'id'):
            partner_id = partner.id
        else:
            partner_id = partner
            partner = self.env['res.partner'].browse(partner_id)
        vals = dict(vals)
        vals.pop('partner_id', None)
        base = {
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': partner_id,
            'amount': 5000.0,
            'payment_date': '2026-08-23',
            'journal_id': self.journal.id,
            'payment_method_id': method.id if method else False,
            'requires_approval': True,
            'approval_state': 'draft',
            'collection_payment_method': 'cash',
            'cash_submission_type': 'cash_to_company',
            'communication': 'CPA-TEST-%s' % self.suffix,
        }
        if getattr(partner, 'customer_advance_account_id', False):
            base['credit_account'] = partner.customer_advance_account_id.id
        base.update(vals)
        return creator.create(base)

    def _create_vendor_payment(self, user=None, vendor=None, **vals):
        creator = self._payment_as_user(user or self.user_so)
        method = self._payment_method('outbound')
        vendor = vendor or self._create_vendor()
        base = {
            'payment_type': 'outbound',
            'partner_type': 'supplier',
            'partner_id': vendor.id,
            'amount': 5000.0,
            'payment_date': '2026-08-23',
            'journal_id': self.journal.id,
            'payment_method_id': method.id if method else False,
            'requires_approval': True,
            'approval_state': 'draft',
            'collection_payment_method': 'cash',
            'cash_submission_type': 'cash_to_company',
            'communication': 'CPA-VENDOR-%s' % self.suffix,
        }
        if getattr(vendor, 'vendor_advance_account_id', False):
            base['credit_account'] = vendor.vendor_advance_account_id.id
        base.update(vals)
        return creator.create(base)

    def _submit(self, payment, user=None):
        with patch(self.PATCH_SMS):
            return self._payment_as_user(user or self.user_so).browse(
                payment.id
            ).action_submit_for_approval()

    def _team_approve(self, payment, user=None):
        return self._payment_as_user(user or self.user_team).browse(
            payment.id
        ).action_team_approve()

    def _manager_approve(self, payment, user=None, mock_finalize=True):
        patches = [patch(self.PATCH_SMS)]
        if mock_finalize:
            patches.append(
                patch(
                    'odoo.addons.custom_multi_invoice_payment.models.'
                    'account_payment.AccountPayment._finalize_customer_payment'
                )
            )
        from contextlib import ExitStack
        with ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            return self._payment_as_user(user or self.user_manager).browse(
                payment.id
            ).action_manager_approve()

    def _manager_approve_finalize(self, payment, user=None):
        """Final approve without mocking posting — integration path."""
        with patch(self.PATCH_SMS):
            return self._payment_as_user(user or self.user_manager).browse(
                payment.id
            ).action_manager_approve()

    def _refresh(self, payment):
        return self.Payment.browse(payment.id)

    def _cheque_vals(self, complete=True):
        vals = {
            'collection_payment_method': 'cheque',
            'cash_submission_type': False,
            'bank_name': 'Dutch Bangla Bank' if complete else False,
            'branch_name': 'Gulshan' if complete else False,
            'cheque_number': 'CHQ-TEST-1' if complete else False,
            'cheque_date': '2026-08-23' if complete else False,
        }
        if complete:
            att = self._create_attachment('cheque.jpg')
            vals['cheque_image_ids'] = [(6, 0, [att.id])]
        else:
            vals['cheque_image_ids'] = [(5, 0, 0)]
        return vals

    def _bank_transfer_vals(self, complete=True):
        vals = {
            'collection_payment_method': 'bank_transfer',
            'cash_submission_type': False,
            'bank_name': 'BRAC Bank' if complete else False,
            'collection_transaction_id': 'TXN-TEST-1' if complete else False,
        }
        if complete:
            att = self._create_attachment('transfer.jpg')
            vals['transfer_receipt_ids'] = [(6, 0, [att.id])]
        else:
            vals['transfer_receipt_ids'] = [(5, 0, 0)]
        return vals

    def _cash_bank_deposit_vals(self, complete=True):
        vals = {
            'collection_payment_method': 'cash',
            'cash_submission_type': 'bank_deposit',
            'bank_name': 'City Bank' if complete else False,
            'branch_name': 'Motijheel' if complete else False,
            'deposit_slip_number': 'DS-TEST-1' if complete else False,
        }
        if complete:
            att = self._create_attachment('deposit.jpg')
            vals['deposit_slip_ids'] = [(6, 0, [att.id])]
        else:
            vals['deposit_slip_ids'] = [(5, 0, 0)]
        return vals

    def _cash_mobile_vals(self, complete=True, provider='bkash'):
        vals = {
            'collection_payment_method': 'cash',
            'cash_submission_type': 'mobile_banking',
            'mobile_provider': provider if complete else False,
            'mobile_account_number': '01799999999' if complete else False,
            'mobile_amount': 3500.0 if complete else 0.0,
            'collection_transaction_id': 'BK-TEST-1' if complete else False,
        }
        if complete:
            att = self._create_attachment('bkash.jpg')
            vals['transfer_receipt_ids'] = [(6, 0, [att.id])]
        else:
            vals['transfer_receipt_ids'] = [(5, 0, 0)]
        return vals
