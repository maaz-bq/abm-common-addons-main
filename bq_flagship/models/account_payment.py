# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    flagship_shop_id = fields.Many2one(
        'flagship.shop', string='Flagship Shop', index=True, copy=False,
    )
    is_flagship_payment = fields.Boolean(
        string='Flagship payment', default=False, copy=False, index=True,
    )

    @api.model
    def _should_finalize_on_create(self, payment):
        if payment.is_flagship_payment:
            return False
        return super(AccountPayment, self)._should_finalize_on_create(payment)

    def _flagship_shop_operator(self):
        user = self.env.user
        return (
            user.has_group('bq_flagship.group_flagship_user')
            or user.has_group('bq_flagship.group_flagship_manager')
        ) and not user.has_group('bq_flagship.group_flagship_admin')

    @api.model
    def default_get(self, fields_list):
        res = super(AccountPayment, self).default_get(fields_list)
        if not self.env.context.get('flagship_payment_form'):
            return res
        shop = self.env['flagship.shop']._flagship_default_shop_for_user()
        if shop:
            res.update({
                'is_flagship_payment': True,
                'flagship_shop_id': shop.id,
                'payment_type': 'inbound',
                'partner_type': 'customer',
            })
            if shop.payment_journal_id and 'journal_id' in fields_list:
                res['journal_id'] = shop.payment_journal_id.id
            if (
                shop.payment_credit_account_id
                and 'credit_account' in self._fields
                and 'credit_account' in fields_list
            ):
                res['credit_account'] = shop.payment_credit_account_id.id
        return res

    @api.model
    def _should_require_collection_approval(self, vals):
        if vals.get('is_flagship_payment') or self.env.context.get(
            'flagship_payment_form',
        ):
            return False
        return super(AccountPayment, self)._should_require_collection_approval(vals)

    @api.model
    def create(self, vals):
        vals = dict(vals)
        if (
            vals.get('is_flagship_payment')
            or self.env.context.get('flagship_payment_form')
        ):
            vals.setdefault('is_flagship_payment', True)
            vals.setdefault('payment_type', 'inbound')
            vals.setdefault('partner_type', 'customer')
            shop = self.env['flagship.shop'].browse(vals.get('flagship_shop_id'))
            if not shop:
                shop = self.env['flagship.shop']._flagship_default_shop_for_user()
            if shop:
                vals.setdefault('flagship_shop_id', shop.id)
                if shop.payment_journal_id and not vals.get('journal_id'):
                    vals['journal_id'] = shop.payment_journal_id.id
            journal = self.env['account.journal'].browse(vals.get('journal_id'))
            if journal and not vals.get('payment_method_id'):
                method = journal.inbound_payment_method_ids[:1]
                if method:
                    vals['payment_method_id'] = method.id
            if 'credit_account' in self._fields and not vals.get('credit_account'):
                if shop and shop.payment_credit_account_id:
                    vals['credit_account'] = shop.payment_credit_account_id.id
                elif vals.get('partner_id'):
                    partner = self.env['res.partner'].sudo().browse(vals['partner_id'])
                    if getattr(partner, 'customer_advance_account_id', False):
                        vals['credit_account'] = partner.customer_advance_account_id.id
            ctx = dict(
                self.env.context,
                cpa_skip_approval=True,
                flagship_payment_form=True,
            )
            if 'requires_approval' in self._fields:
                vals['requires_approval'] = False
            if 'collection_payment_method' in self._fields:
                vals.setdefault('collection_payment_method', 'cash')
            payment = super(AccountPayment, self.with_context(ctx)).create(vals)
            return payment
        return super(AccountPayment, self).create(vals)

    def write(self, vals):
        if self._flagship_shop_operator():
            locked = {
                'payment_type', 'partner_type', 'journal_id', 'flagship_shop_id',
                'is_flagship_payment',
            } & set(vals)
            if locked and self.filtered('is_flagship_payment'):
                raise AccessError(_(
                    'Flagship payments use fixed receive-money settings from the shop.'
                ))
        return super(AccountPayment, self).write(vals)

    @api.depends(
        'invoice_ids', 'payment_type', 'partner_type', 'partner_id',
        'is_flagship_payment', 'flagship_shop_id', 'flagship_shop_id.payment_credit_account_id',
    )
    def _compute_destination_account_id(self):
        super(AccountPayment, self)._compute_destination_account_id()
        for payment in self.filtered(
            lambda p: p.is_flagship_payment and p.flagship_shop_id.payment_credit_account_id,
        ):
            payment.destination_account_id = payment.flagship_shop_id.payment_credit_account_id

    def _flagship_assert_can_register(self, payments):
        for payment in payments:
            if not payment.is_flagship_payment:
                raise UserError(_('This action is only for flagship payments.'))
            shop = payment.flagship_shop_id
            if not shop:
                raise UserError(_('Set a flagship shop on the payment.'))
            if self.env.user not in shop.user_ids and not self.env.user.has_group(
                'bq_flagship.group_flagship_admin',
            ):
                raise AccessError(_('You cannot register payments for this shop.'))
            if not payment.journal_id:
                raise UserError(_('Configure a payment journal on the shop.'))
            if payment.partner_id and not payment.partner_id.is_flagship:
                raise ValidationError(_(
                    'Only flagship customers can be used on flagship payments.'
                ))

    def _flagship_sudo_post_env(self, payments):
        return payments.sudo().with_context(cpa_skip_approval=True)

    def _flagship_post_payments(self, payments):
        payments = payments.filtered(lambda p: p.state == 'draft')
        if not payments:
            raise UserError(_('Payment is already registered.'))
        if not self.env.su:
            self._flagship_assert_can_register(payments)
        sudo = self._flagship_sudo_post_env(payments)
        try:
            return super(AccountPayment, sudo)._finalize_customer_payment()
        except AttributeError:
            return super(AccountPayment, sudo).post()

    def _flagship_split(self):
        flagship = self.filtered('is_flagship_payment')
        return flagship, self - flagship

    def _finalize_customer_payment(self):
        flagship, rest = self._flagship_split()
        res = True
        if rest:
            res = super(AccountPayment, rest)._finalize_customer_payment()
        if flagship:
            res = self._flagship_post_payments(flagship) and res
        return res

    def post(self):
        flagship, rest = self._flagship_split()
        res = True
        if rest:
            res = super(AccountPayment, rest).post()
        if flagship:
            res = self._flagship_post_payments(flagship) and res
        return res

    def post_for_discount(self):
        flagship, rest = self._flagship_split()
        res = True
        if rest:
            res = super(AccountPayment, rest).post_for_discount()
        if flagship:
            if not self.env.su:
                self._flagship_assert_can_register(flagship)
            res = super(
                AccountPayment, self._flagship_sudo_post_env(flagship),
            ).post_for_discount() and res
        return res

    def post_payment(self):
        flagship, rest = self._flagship_split()
        res = True
        if rest:
            res = super(AccountPayment, rest).post_payment()
        if flagship:
            if not self.env.su:
                self._flagship_assert_can_register(flagship)
            res = super(
                AccountPayment, self._flagship_sudo_post_env(flagship),
            ).post_payment() and res
        return res

    def action_flagship_register(self):
        """Validate and post without the collection approval workflow."""
        to_post = self.filtered(lambda p: p.is_flagship_payment and p.state == 'draft')
        if not to_post:
            raise UserError(_('Payment is already registered.'))
        return self._flagship_post_payments(to_post)