import logging

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)


class AccountPaymentApproval(models.Model):
    _inherit = 'account.payment'

    requires_approval = fields.Boolean(
        string='Requires Approval',
        default=False,
        copy=False,
        index=True,
    )
    approval_state = fields.Selection([
        ('draft', 'Draft'),
        ('pending_review', 'Pending Review'),
        ('pending_approval', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('returned', 'Returned for Correction'),
        ('cancelled', 'Cancelled'),
    ], string='Approval Status', default='draft', tracking=True, copy=False, index=True)

    collection_user_id = fields.Many2one(
        'res.users',
        string='Collection Person',
        default=lambda self: self.env.user,
        readonly=True,
        copy=False,
    )
    balance_at_submission = fields.Float(
        string='Balance at Submission',
        readonly=True,
        copy=False,
    )
    remaining_balance_after_approval = fields.Float(
        string='Remaining Balance After Approval',
        readonly=True,
        copy=False,
    )
    retailer_name = fields.Char(string='Retailer Name')
    retailer_mobile = fields.Char(string='Retailer Mobile')
    retailer_address = fields.Text(string='Retailer Address')

    collection_payment_method = fields.Selection([
        ('cheque', 'Cheque'),
        ('bank_transfer', 'Bank Transfer'),
        ('cash', 'Cash'),
    ], string='Collection Method', tracking=True)
    cash_submission_type = fields.Selection([
        ('bank_deposit', 'Bank Deposit'),
        ('mobile_banking', 'Mobile Banking'),
        ('cash_to_company', 'Cash to Company'),
    ], string='Cash Submission Type', tracking=True)

    bank_name = fields.Char()
    branch_name = fields.Char()
    cheque_number = fields.Char()
    cheque_date = fields.Date()
    collection_transaction_id = fields.Char(string='Transaction ID')
    deposit_slip_number = fields.Char()
    mobile_provider = fields.Selection([
        ('bkash', 'bKash'),
        ('nagad', 'Nagad'),
        ('other', 'Others'),
    ], string='Mobile Banking Provider')
    mobile_account_number = fields.Char(string='Mobile Account Number')
    mobile_amount = fields.Monetary(string='Mobile Banking Amount', currency_field='currency_id')

    cheque_image_ids = fields.Many2many(
        'ir.attachment',
        'cpa_cheque_attachment_rel',
        'payment_id',
        'attachment_id',
        string='Cheque Images',
    )
    deposit_slip_ids = fields.Many2many(
        'ir.attachment',
        'cpa_deposit_slip_attachment_rel',
        'payment_id',
        'attachment_id',
        string='Deposit Slip Images',
    )
    transfer_receipt_ids = fields.Many2many(
        'ir.attachment',
        'cpa_transfer_receipt_attachment_rel',
        'payment_id',
        'attachment_id',
        string='Transfer Receipt Images',
    )
    other_document_ids = fields.Many2many(
        'ir.attachment',
        'cpa_other_document_attachment_rel',
        'payment_id',
        'attachment_id',
        string='Other Supporting Documents',
    )

    approval_ids = fields.One2many(
        'account.payment.approval',
        'payment_id',
        string='Approval History',
    )

    can_submit = fields.Boolean(compute='_compute_approval_permissions')
    can_team_approve = fields.Boolean(compute='_compute_approval_permissions')
    can_manager_approve = fields.Boolean(compute='_compute_approval_permissions')
    can_team_return = fields.Boolean(compute='_compute_approval_permissions')
    can_manager_return = fields.Boolean(compute='_compute_approval_permissions')
    can_reject = fields.Boolean(compute='_compute_approval_permissions')
    can_cancel = fields.Boolean(compute='_compute_approval_permissions')
    can_edit_collection = fields.Boolean(compute='_compute_approval_permissions')

    _APPROVAL_EDITABLE_STATES = ('draft', 'returned')
    _TERMINAL_APPROVAL_STATES = frozenset({'rejected', 'cancelled'})
    _WORKFLOW_WRITE_FIELDS = frozenset({
        'approval_state',
        'balance_at_submission',
        'remaining_balance_after_approval',
        'state',
        'move_name',
        'invoice_ids',
        'name',
        'credit_account',
        'extra_amount',
    })
    _POST_APPROVAL_WRITE_FIELDS = frozenset({
        'is_checked_acc',
    })

    CPA_SMS_CODE_SUBMITTED = 'payment_submitted'
    CPA_SMS_CODE_APPROVED = 'payment_approved'
    CPA_SMS_CODE_REJECTED = 'payment_rejected'
    GROUP_APPROVAL_SUPPORT = (
        'custom_customer_payment_approval.group_payment_approval_support'
    )

    @api.model
    def _user_is_approval_support(self):
        return self.env.user.has_group(self.GROUP_APPROVAL_SUPPORT)
    @api.model
    def _should_require_collection_approval(self, vals):
        # custom_customer_money_receipt runs its own approval flow and posts the
        # payment only once that flow completes, so it must not be routed here.
        if self.env.context.get('cpa_skip_approval') or self.env.context.get(
            'from_customer_money_receipt'
        ):
            return False
        payment_type = vals.get('payment_type') or self.env.context.get(
            'default_payment_type'
        )
        partner_type = vals.get('partner_type') or self.env.context.get(
            'default_partner_type'
        )
        return (
            payment_type in ('inbound', 'outbound')
            and partner_type in ('customer', 'supplier')
        )

    @api.model
    def _payment_sequence_code(self, payment_type, partner_type):
        if payment_type == 'transfer':
            return 'account.payment.transfer'
        return {
            ('customer', 'inbound'): 'account.payment.customer.invoice',
            ('customer', 'outbound'): 'account.payment.customer.refund',
            ('supplier', 'inbound'): 'account.payment.supplier.refund',
            ('supplier', 'outbound'): 'account.payment.supplier.invoice',
        }.get((partner_type, payment_type))

    def _assign_payment_name(self):
        """Reserve the payment number as soon as the record is saved.

        Posting keeps its own ``if not rec.name`` guard, so the number stays
        stable from draft through final approval.
        """
        for payment in self:
            if payment.name:
                continue
            code = self._payment_sequence_code(
                payment.payment_type, payment.partner_type,
            )
            if not code:
                continue
            name = self.env['ir.sequence'].next_by_code(
                code, sequence_date=payment.payment_date,
            )
            if name:
                payment.with_context(
                    cpa_approval_workflow_write=True,
                ).sudo().write({'name': name})
        return True

    @api.model
    def create(self, vals):
        if self._should_require_collection_approval(vals):
            vals['requires_approval'] = True
            vals.setdefault('approval_state', 'draft')
            vals.setdefault('collection_user_id', self.env.user.id)
        payment = super().create(vals)
        payment._assign_payment_name()
        return payment

    def _is_customer_collection(self):
        self.ensure_one()
        return self.payment_type == 'inbound' and self.partner_type == 'customer'

    def _set_terminal_approval_state(self, approval_state):
        """Set a terminal workflow status and align internal accounting state."""
        self.ensure_one()
        self.with_context(cpa_approval_workflow_write=True).write({
            'approval_state': approval_state,
            'state': 'cancelled',
        })

    def action_register_draft_for_approval(self):
        """Close the Register Payment dialog and open the created draft payment.

        The record is already saved by the time this button runs, so nothing
        needs to be posted here: the SOP approval workflow takes over.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Payment'),
            'res_model': 'account.payment',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def _raise_if_collection_post_blocked(self):
        if self.env.context.get('cpa_approval_workflow_write'):
            return
        for payment in self.filtered(
            lambda p: p.requires_approval and p.approval_state != 'approved'
        ):
            raise UserError(_(
                'Collection payments must be final-approved before posting.'
            ))

    def post(self):
        self._raise_if_collection_post_blocked()
        return super().post()

    def post_for_discount(self):
        self._raise_if_collection_post_blocked()
        return super().post_for_discount()

    def post_payment(self):
        self._raise_if_collection_post_blocked()
        return super().post_payment()

    def set_journal_account(self):
        self._raise_if_collection_post_blocked()
        return super().set_journal_account()

    def custom_post(self, payment_amounts, customer_payment):
        self._raise_if_collection_post_blocked()
        return super().custom_post(payment_amounts, customer_payment)

    def _finalize_customer_payment(self):
        self._raise_if_collection_post_blocked()
        return super()._finalize_customer_payment()

    def _should_finalize_on_create(self, payment):
        if payment.requires_approval:
            return False
        return super()._should_finalize_on_create(payment)

    def _should_send_finalize_sms(self, payment):
        if payment.requires_approval:
            return False
        return super()._should_send_finalize_sms(payment)

    @api.depends('approval_state', 'requires_approval', 'state')
    @api.depends_context('uid')
    def _compute_approval_permissions(self):
        user = self.env.user
        is_so = user.has_group(
            'custom_customer_payment_approval.group_payment_approval_sales_officer'
        )
        is_team = user.has_group(
            'custom_customer_payment_approval.group_payment_approval_accounts_team'
        )
        is_manager = user.has_group(
            'custom_customer_payment_approval.group_payment_approval_accounts_manager'
        )
        is_support = user.has_group(self.GROUP_APPROVAL_SUPPORT)
        editable = self._APPROVAL_EDITABLE_STATES
        for payment in self:
            if not payment.requires_approval:
                payment.can_submit = False
                payment.can_edit_collection = True
                payment.can_cancel = False
                payment.can_team_approve = False
                payment.can_team_return = False
                payment.can_manager_approve = False
                payment.can_manager_return = False
                payment.can_reject = False
                continue
            can_workflow_edit = payment.approval_state in editable
            payment.can_submit = can_workflow_edit and (is_so or is_support)
            payment.can_edit_collection = can_workflow_edit and (is_so or is_support)
            payment.can_cancel = payment.approval_state == 'draft' and is_so
            payment.can_team_approve = (
                payment.approval_state == 'pending_review'
                and (is_team or is_support)
            )
            payment.can_team_return = (
                payment.approval_state == 'pending_review'
                and (is_team or is_support)
            )
            payment.can_manager_approve = (
                payment.approval_state == 'pending_approval'
                and (is_manager or is_support)
            )
            payment.can_manager_return = (
                payment.approval_state == 'pending_approval'
                and (is_manager or is_support)
            )
            payment.can_reject = (
                (payment.approval_state == 'pending_review' and (is_team or is_support))
                or (
                    payment.approval_state == 'pending_approval'
                    and (is_manager or is_support)
                )
            )

    def write(self, vals):
        if vals.get('approval_state') in self._TERMINAL_APPROVAL_STATES:
            vals = dict(vals)
            vals['state'] = 'cancelled'
        if vals and not self.env.su and not self.env.context.get(
            'cpa_approval_workflow_write'
        ):
            user = self.env.user
            is_team = user.has_group(
                'custom_customer_payment_approval.group_payment_approval_accounts_team'
            )
            is_manager = user.has_group(
                'custom_customer_payment_approval.group_payment_approval_accounts_manager'
            )
            is_support = user.has_group(self.GROUP_APPROVAL_SUPPORT)
            is_account_manager = user.has_group('account.group_account_manager')
            chatter_fields = {
                'message_main_attachment_id',
                'message_follower_ids',
                'activity_ids',
            }
            for payment in self.filtered('requires_approval'):
                if payment.approval_state in self._APPROVAL_EDITABLE_STATES:
                    continue
                if payment.approval_state == 'pending_review' and (is_team or is_support):
                    continue
                if payment.approval_state == 'pending_approval' and (
                    is_manager or is_support
                ):
                    if set(vals.keys()) <= (self._WORKFLOW_WRITE_FIELDS | chatter_fields):
                        continue
                if (
                    payment.approval_state == 'approved'
                    and is_account_manager
                    and set(vals.keys()) <= (self._POST_APPROVAL_WRITE_FIELDS | chatter_fields)
                ):
                    continue
                blocked = set(vals.keys()) - chatter_fields
                if blocked:
                    raise UserError(_(
                        'You can only edit collection payments in Draft or '
                        'Returned for Correction approval state.'
                    ))
        return super().write(vals)

    def unlink(self):
        for payment in self.filtered('requires_approval'):
            if payment.approval_state != 'draft':
                raise UserError(_(
                    'Only draft collection payments awaiting approval can be deleted.'
                ))
        return super().unlink()

    @api.constrains('approval_state', 'state', 'requires_approval')
    def _check_approval_accounting_state_alignment(self):
        for payment in self.filtered('requires_approval'):
            if payment.approval_state in self._TERMINAL_APPROVAL_STATES:
                if payment.state != 'cancelled':
                    raise ValidationError(_(
                        'Rejected or cancelled collection payments must have '
                        'accounting status Cancelled.'
                    ))

    @api.constrains('collection_payment_method', 'cash_submission_type', 'requires_approval')
    def _check_cash_submission(self):
        for payment in self.filtered('requires_approval'):
            if payment.collection_payment_method == 'cash' and not payment.cash_submission_type:
                raise ValidationError(_(
                    'Please select how cash was submitted to the company.'
                ))

    def _log_approval(self, action, from_state, to_state, remarks=None, return_target=None):
        self.ensure_one()
        self.env['account.payment.approval'].sudo().create({
            'payment_id': self.id,
            'user_id': self.env.user.id,
            'action': action,
            'from_state': from_state,
            'to_state': to_state,
            'remarks': remarks,
            'return_target': return_target,
        })

    def _finalize_approved_payment(self):
        """Post the payment once final approval is granted.

        Customer collections go through the custom_multi_invoice_payment
        finalize logic (advance/credit account handling, invoice allocation).
        Supplier payments must not: that logic rewrites every credit line with
        the credit account, which on an outbound entry is the bank line.
        """
        for payment in self:
            if payment.partner_type == 'supplier':
                if payment.payment_line_ids:
                    payment.post_payment()
                else:
                    payment.post()
            else:
                payment._finalize_customer_payment()
        return True

    @api.model
    def _get_cpa_sms_template(self, template_code):
        """Find the SMS template by stable code (survives delete/recreate from UI)."""
        return self.env['sms.template'].sudo().search([
            ('cpa_template_code', '=', template_code),
            ('model', '=', 'account.payment'),
        ], limit=1)

    def _send_approval_sms_from_template(self, template_code):
        self.ensure_one()
        if not self._is_customer_collection():
            return
        partner = self.partner_id
        mobile = partner.mobile
        if not mobile:
            self.message_post(body=_(
                'No SMS sent: customer has no mobile number.'
            ))
            return
        if hasattr(partner, 'receive_customer_payment_sms'):
            if not partner.receive_customer_payment_sms:
                self.message_post(body=_(
                    'SMS skipped: customer opted out of payment SMS.'
                ))
                return
        template = self._get_cpa_sms_template(template_code)
        if not template:
            self.message_post(body=_(
                'SMS template with code "%s" was not found. Create an Account '
                'Payment SMS template with this Template Code to restore '
                'sending.'
            ) % template_code)
            return
        if not template.cpa_sms_enabled:
            self.message_post(body=_(
                'SMS skipped: template "%s" (code %s) is turned off.'
            ) % (template.name, template_code))
            return
        bodies = template._get_translated_bodies([self.id])
        message = bodies.get(self.id)
        if not message:
            self.message_post(body=_(
                'SMS template "%s" produced an empty message.'
            ) % template.name)
            return
        try:
            self.env['sms.api'].sudo().custom_send_ssl_sms_api(mobile, message)
            self.message_post(body=_(
                'SMS sent to %s using template "%s".'
            ) % (mobile, template.name))
        except Exception as exc:
            _logger.warning('SMS failed for payment %s: %s', self.name or self.id, exc)
            self.message_post(body=_(
                'Failed to send SMS (%s): %s'
            ) % (template.name, exc))

    def _approval_advance_account(self):
        self.ensure_one()
        partner = self.partner_id
        if self.partner_type == 'supplier':
            return partner.vendor_advance_account_id
        return partner.customer_advance_account_id

    def _validate_before_submit(self):
        self.ensure_one()
        if not self.journal_id:
            raise UserError(_('Please select a payment journal before submitting.'))
        if not self.amount or self.amount <= 0:
            raise UserError(_('Payment amount must be greater than zero.'))
        advance_account = self._approval_advance_account()
        if not self.credit_account and advance_account:
            self.credit_account = advance_account
        if not self.credit_account:
            if self.partner_type == 'supplier':
                raise UserError(_('Please set the credit account for this vendor.'))
            raise UserError(_('Please set the credit account for this customer.'))
        if self.collection_payment_method == 'cheque':
            missing = []
            if not self.bank_name:
                missing.append(_('Bank Name'))
            if not self.branch_name:
                missing.append(_('Branch Name'))
            if not self.cheque_number:
                missing.append(_('Cheque Number'))
            if not self.cheque_date:
                missing.append(_('Cheque Date'))
            if not self.cheque_image_ids:
                missing.append(_('Cheque Image(s)'))
            if missing:
                raise UserError(_('Missing required cheque fields: %s') % ', '.join(missing))
        elif self.collection_payment_method == 'bank_transfer':
            missing = []
            if not self.bank_name:
                missing.append(_('Bank Name'))
            if not self.collection_transaction_id:
                missing.append(_('Transaction ID'))
            if not self.transfer_receipt_ids:
                missing.append(_('Transfer Receipt/Image(s)'))
            if missing:
                raise UserError(_('Missing required bank transfer fields: %s') % ', '.join(missing))
        elif self.collection_payment_method == 'cash':
            if self.cash_submission_type == 'bank_deposit':
                missing = []
                if not self.bank_name:
                    missing.append(_('Bank Name'))
                if not self.branch_name:
                    missing.append(_('Branch Name'))
                if not self.deposit_slip_number:
                    missing.append(_('Deposit Slip Number'))
                if not self.deposit_slip_ids:
                    missing.append(_('Deposit Slip Image(s)'))
                if missing:
                    raise UserError(_('Missing required bank deposit fields: %s') % ', '.join(missing))
            elif self.cash_submission_type == 'mobile_banking':
                missing = []
                if not self.mobile_provider:
                    missing.append(_('Provider'))
                if not self.mobile_account_number:
                    missing.append(_('Account Number'))
                if not self.mobile_amount:
                    missing.append(_('Amount'))
                if not self.collection_transaction_id:
                    missing.append(_('Transaction ID'))
                if not self.transfer_receipt_ids:
                    missing.append(_('Screenshot/Image'))
                if missing:
                    raise UserError(_('Missing required mobile banking fields: %s') % ', '.join(missing))

    def action_submit_for_approval(self):
        for payment in self:
            if not payment.can_submit:
                raise AccessError(_('You cannot submit this payment.'))
            payment._validate_before_submit()
            partner = payment.partner_id
            balance = partner.credit - partner.debit if partner else 0.0
            from_state = payment.approval_state
            payment.write({
                'approval_state': 'pending_review',
                'balance_at_submission': balance,
            })
            payment._log_approval('submit', from_state, 'pending_review')
            payment._send_approval_sms_from_template(
                payment.CPA_SMS_CODE_SUBMITTED,
            )
        return True

    def action_team_approve(self):
        for payment in self:
            if not payment.can_team_approve:
                raise AccessError(_('You cannot approve this payment.'))
            from_state = payment.approval_state
            payment.write({'approval_state': 'pending_approval'})
            payment._log_approval('approve_team', from_state, 'pending_approval')
        return True

    def action_manager_approve(self):
        for payment in self:
            if not payment.can_manager_approve:
                raise AccessError(_('You cannot give final approval.'))
            if payment.state == 'posted':
                raise UserError(_('This payment is already posted.'))
            payment = payment.with_context(cpa_approval_workflow_write=True)
            advance_account = payment._approval_advance_account()
            if not payment.credit_account and advance_account:
                payment.write({'credit_account': advance_account.id})
            payment._finalize_approved_payment()
            from_state = payment.approval_state
            remaining = payment.partner_id.credit - payment.partner_id.debit
            payment.write({
                'approval_state': 'approved',
                'remaining_balance_after_approval': remaining,
            })
            payment._log_approval('approve_manager', from_state, 'approved')
            payment._send_approval_sms_from_template(
                payment.CPA_SMS_CODE_APPROVED,
            )
        return True

    def action_cancel_collection(self):
        for payment in self:
            if not payment.can_cancel:
                raise AccessError(_('You cannot cancel this payment.'))
            from_state = payment.approval_state
            payment._set_terminal_approval_state('cancelled')
            payment._log_approval('cancel', from_state, 'cancelled')
        return True

    def action_open_reject_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reject Payment'),
            'res_model': 'account.payment.reject.return.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_payment_id': self.id,
                'default_action_type': 'reject',
            },
        }

    def action_open_team_return_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Return for Correction'),
            'res_model': 'account.payment.reject.return.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_payment_id': self.id,
                'default_action_type': 'return_team',
            },
        }

    def action_open_manager_return_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Return for Correction'),
            'res_model': 'account.payment.reject.return.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_payment_id': self.id,
                'default_action_type': 'return_manager',
            },
        }

    def process_reject(self, remarks=None):
        for payment in self:
            if not payment.can_reject:
                raise AccessError(_('You cannot reject this payment.'))
            from_state = payment.approval_state
            payment._set_terminal_approval_state('rejected')
            payment._log_approval('reject', from_state, 'rejected', remarks=remarks)
            payment._send_approval_sms_from_template(
                payment.CPA_SMS_CODE_REJECTED,
            )

    def process_return_team(self, remarks=None):
        for payment in self:
            if not payment.can_team_return:
                raise AccessError(_('You cannot return this payment.'))
            from_state = payment.approval_state
            payment.write({'approval_state': 'returned'})
            payment._log_approval(
                'return', from_state, 'returned',
                remarks=remarks, return_target='sales_officer',
            )

    def process_return_manager(self, remarks=None, return_target='sales_officer'):
        for payment in self:
            if not payment.can_manager_return:
                raise AccessError(_('You cannot return this payment.'))
            from_state = payment.approval_state
            payment.write({'approval_state': 'returned'})
            payment._log_approval(
                'return', from_state, 'returned',
                remarks=remarks, return_target=return_target,
            )
