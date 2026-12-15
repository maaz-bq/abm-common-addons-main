import logging
from datetime import date
from odoo import _, models, fields, api
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare

_logger = logging.getLogger(__name__)


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    remarks = fields.Text(string="Remarks")
    extra_amount = fields.Float(string='Extra Amount', default=0.0)
    credit_account = fields.Many2one('account.account')
    payment_line_ids = fields.One2many('account.payment.invoice.line', 'payment_id', string='Invoice Line')
    partner_balance_amt = fields.Float(string="Balance", related="partner_id.due_amount")
    is_checked_acc = fields.Boolean(string='Check Account', tracking=True, store=True)
    allow_discount = fields.Boolean(string='Allow Discount?', default=False)
    discount_account = fields.Many2one('account.account', string='Discount Account')

    def _send_payment_sms_to_customer(self):
        """Send SMS to customers for all payments in the recordset."""

        for payment in self:
            partner = payment.partner_id
            mobile = partner.mobile

            if not getattr(partner, 'receive_customer_payment_sms', True):
                payment.message_post(
                    body="No SMS was sent to the customer because the 'Receive Customer Payment SMS' field is set to False."
                )
                continue

            if not mobile:
                payment.message_post(
                    body="No SMS was sent as the customer does not have a mobile number."
                )
                continue

            msg_text = (
                "Received With Thanks for Your Payment Amount of Taka {amount}\n"
                "Sincerely,\n"
                "{company} Accounts Dept."
            ).format(
                amount=payment.amount,
                company=payment.company_id.name or self.env.company.name
            )

            try:
                response = self.env['sms.api'].sudo().custom_send_ssl_sms_api(mobile, msg_text)
                payment.message_post(body=f"SMS sent to {mobile} for payment {payment.name}.")
            except Exception as e:
                payment.message_post(body=f"Failed to send SMS for payment {payment.name}. Error: {str(e)}")
            
            return True

    def post_for_discount(self):
        """ Create the journal items for the payment and update the payment's state to 'posted'.
            A journal entry is created containing an item in the source liquidity account (selected journal's default_debit or default_credit)
            and another in the destination reconcilable account (see _compute_destination_account_id).
            If invoice_ids is not empty, there will be one reconcilable move line per invoice to reconcile with.
            If the payment is a transfer, a second journal entry is created in the destination journal to receive money from the transfer account.
        """
        AccountMove = self.env['account.move'].with_context(default_type='entry')
        for rec in self:
            self._validate_amount()

            if rec.state != 'draft':
                raise UserError(_("Only a draft payment can be posted."))

            if any(inv.state != 'posted' for inv in rec.invoice_ids):
                raise ValidationError(_("The payment cannot be processed because the invoice is not open!"))

            # keep the name in case of a payment reset to draft
            if not rec.name:
                # Use the right sequence to set the name
                if rec.payment_type == 'transfer':
                    sequence_code = 'account.payment.transfer'
                else:
                    if rec.partner_type == 'customer':
                        if rec.payment_type == 'inbound':
                            sequence_code = 'account.payment.customer.invoice'
                        if rec.payment_type == 'outbound':
                            sequence_code = 'account.payment.customer.refund'
                    if rec.partner_type == 'supplier':
                        if rec.payment_type == 'inbound':
                            sequence_code = 'account.payment.supplier.refund'
                        if rec.payment_type == 'outbound':
                            sequence_code = 'account.payment.supplier.invoice'
                rec.name = self.env['ir.sequence'].next_by_code(sequence_code, sequence_date=rec.payment_date)
                if not rec.name and rec.payment_type != 'transfer':
                    raise UserError(_("You have to define a sequence for %s in your company.") % (sequence_code,))

            moves = AccountMove.create(rec._prepare_payment_moves())
            moves.filtered(lambda move: move.journal_id.post_at != 'bank_rec').post()

            # Update the state / move before performing any reconciliation.
            move_name = self._get_move_name_transfer_separator().join(moves.mapped('name'))
            rec.write({'state': 'posted', 'move_name': move_name})

            if rec.payment_type in ('inbound', 'outbound'):
                # ==== 'inbound' / 'outbound' ====
                if rec.invoice_ids:
                    for inv in rec.invoice_ids:
                        move_lines_for_relevant_invoice = moves[0].line_ids.filtered(
                            lambda line: line.reference == inv.name)
                        (move_lines_for_relevant_invoice + inv.line_ids).filtered(
                            lambda line: not line.reconciled and line.account_id == rec.destination_account_id and not (
                                    line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label)) \
                            .reconcile()

                    (moves[0] + rec.invoice_ids).line_ids \
                        .filtered(
                        lambda line: not line.reconciled and line.account_id == rec.destination_account_id and not (
                                line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label)) \
                        .reconcile()
            elif rec.payment_type == 'transfer':
                # ==== 'transfer' ====
                moves.mapped('line_ids') \
                    .filtered(lambda line: line.account_id == rec.company_id.transfer_account_id) \
                    .reconcile()

        return True

    def _prepare_payment_moves(self):
        vals = super(AccountPayment, self)._prepare_payment_moves()
        line_ids = vals[0]['line_ids'].copy()

        ### Calculate the total discount
        temp = []
        total_discount = 0
        for rec in self.payment_line_ids:
            total_discount += rec.discount
            temp.append({
                'discount': rec.discount,
                'ref': rec.display_name,
            })

        ### Add discount line
        if self.allow_discount:
            if total_discount > 0:
                vals[0]['line_ids'].append((0, 0, {'name': 'Discount', 'amount_currency': 0.0, 'currency_id': False,
                                                   'debit': total_discount, 'credit': 0.0,
                                                   'date_maturity': date.today(),
                                                   'partner_id': self.partner_id.id,
                                                   'account_id': self.discount_account.id,
                                                   'payment_id': self.id}))

                for line in line_ids:
                    if line[2]['credit'] > 0:
                        for iterate in temp:
                            if iterate['discount'] > 0:
                                vals[0]['line_ids'].append((0, 0,
                                                            {
                                                                'name': f"Customer Discount for {iterate['ref']}",
                                                                'amount_currency': 0.0,
                                                                'currency_id': False, 'debit': 0.0,
                                                                'credit': iterate['discount'],
                                                                'date_maturity': date.today(),
                                                                'reference': iterate['ref'],
                                                                'partner_id': line[2]['partner_id'],
                                                                'account_id': line[2]['account_id'],
                                                                'payment_id': line[2]['payment_id']}))

        return vals

    def _validate_amount(self):
        if self.allow_discount:
            if self.amount > 0 and self.payment_line_ids:
                total_amount = 0
                total_discount = 0
                total_due_amount = 0

                for rec in self.payment_line_ids:
                    if rec.discount > rec.total_amount:
                        raise ValidationError(
                            _(f"Discount {rec.discount} is bigger than Due Amount {rec.due_amount}"))
                    if rec.discount + rec.amount > rec.total_amount:
                        raise ValidationError(
                            _(f"Discount {rec.discount} + Amount {rec.amount} total = {rec.discount + rec.amount} is greater than the Amount {rec.due_amount}"))
                    else:
                        total_amount += rec.amount
                        total_due_amount += rec.due_amount
                        total_discount += rec.discount

                if total_amount < self.amount:
                    raise ValidationError(_(f'Total Amount {total_amount} is less than Amount {self.amount}'))

                if total_discount + total_amount > total_due_amount:
                    raise ValidationError(
                        _(f"Total Amount {total_amount} and Discount Amount {total_discount} = {total_amount + total_discount} is greater than Due Total {total_due_amount}"))
                        
                self.extra_amount = total_amount - self.amount
        else:
            self._onchange_payment_amount_distribution()

    def action_checked_account(self):
        self.is_checked_acc = True

    @api.onchange('currency_id')
    def _onchange_currency(self):
        self.amount = abs(
            self._compute_payment_amount(self.invoice_ids, self.currency_id, self.journal_id, self.payment_date))
        if self.journal_id:  # TODO: only return if currency differ?
            return {'value': {'journal_id': None}}

        # Set by default the first liquidity journal having this currency if exists.
        domain = [('type', 'in', ('bank', 'cash')), ('currency_id', '=', self.currency_id.id)]
        if self.invoice_ids:
            domain.append(('company_id', '=', self.invoice_ids[0].company_id.id))
        journal = self.env['account.journal'].search(domain, limit=1)
        if journal:
            return {'value': {'journal_id': None}}

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_type == 'customer':
            self.credit_account = self.partner_id.customer_advance_account_id.id
        else:
            self.credit_account = self.partner_id.vendor_advance_account_id.id

    def _should_finalize_on_create(self, payment):
        """Return False to keep the payment in draft after create."""
        if self.env.context.get('active_id'):
            return False
        return True

    def _should_send_finalize_sms(self, payment):
        return (
            payment.state == 'posted'
            and payment.payment_type == 'inbound'
            and payment.partner_type == 'customer'
        )

    def _finalize_customer_payment(self):
        """Update invoices, post journal entries, and send payment SMS."""
        for payment in self:
            if payment.state == 'posted':
                continue
            inv_ids = []
            sum_amount = 0
            discount = 0
            due_amount = 0
            total = payment.amount
            if payment.payment_line_ids:
                for line in payment.payment_line_ids:
                    if line.discount + line.amount > line.due_amount:
                        raise ValidationError(
                            _("Discount %(discount)s + amount %(amount)s total = %(total)s is bigger than due amount %(due)s") % {
                                'discount': line.discount,
                                'amount': line.amount,
                                'total': line.discount + line.amount,
                                'due': line.due_amount,
                            })
                    if line.amount > 0:
                        sum_amount += line.amount
                        discount += line.discount
                        due_amount += line.due_amount
                        inv_ids.append(line.move_id.id)
                        net_amount = line.due_amount - line.amount
                        total_amount = line.paid_amount + line.amount
                        line.move_id.amount_residual_signed = net_amount
                        line.move_id.amount_residual = net_amount
                        if line.move_id.type == 'out_invoice':
                            line.move_id.payment_amount = total_amount
                        else:
                            line.move_id.payment_amount = net_amount
                        if line.move_id.amount_residual < 1:
                            line.move_id.invoice_payment_state = 'paid'
                precision = payment.currency_id.rounding
                collected = sum_amount + payment.extra_amount
                if float_compare(sum_amount, total, precision_rounding=precision) > 0:
                    raise ValidationError(
                        _("Collection amount %(sum)s is bigger than total amount %(total)s") % {
                            'sum': sum_amount,
                            'total': total,
                        })
                if float_compare(collected, total, precision_rounding=precision) != 0:
                    raise ValidationError(
                        _("Collection amount %(sum)s is not equal to total amount %(total)s") % {
                            'sum': sum_amount,
                            'total': total,
                        })
                if float_compare(
                    discount + sum_amount, due_amount, precision_rounding=precision,
                ) > 0:
                    raise ValidationError(
                        _("Total amount %(sum)s and discount amount %(discount)s = %(total)s is greater than due amount %(due)s") % {
                            'sum': sum_amount,
                            'discount': discount,
                            'total': sum_amount + discount,
                            'due': due_amount,
                        })
                payment.write({'invoice_ids': [(6, 0, inv_ids)]})
                if payment.extra_amount != 0:
                    payment.post_payment_amount()
                else:
                    payment.post_payment()
            else:
                payment.set_journal_account()
            if payment._should_send_finalize_sms(payment):
                payment._send_payment_sms_to_customer()
        return True

    @api.model
    def create(self, vals):
        res = super(AccountPayment, self).create(vals)
        for payment in res:
            if payment._should_finalize_on_create(payment):
                payment._finalize_customer_payment()
        return res
    
    def set_journal_account(self):
        AccountMove = self.env['account.move'].with_context(default_type='entry')
        if not self.name:
            if self.payment_type == 'transfer':
                sequence_code = 'account.payment.transfer'
            else:
                if self.partner_type == 'customer':
                    if self.payment_type == 'inbound':
                        sequence_code = 'account.payment.customer.invoice'
                    if self.payment_type == 'outbound':
                        sequence_code = 'account.payment.customer.refund'
                if self.partner_type == 'supplier':
                    if self.payment_type == 'inbound':
                        sequence_code = 'account.payment.supplier.refund'
                    if self.payment_type == 'outbound':
                        sequence_code = 'account.payment.supplier.invoice'
            self.name = self.env['ir.sequence'].next_by_code(sequence_code, sequence_date=self.payment_date)
            if not self.name and self.payment_type != 'transfer':
                raise UserError(_("You have to define a sequence for %s in your company.") % (sequence_code,))
        # Custom part ------------------------ start
        # Getting invoice line data's, and add another credit account line for extra amount
        payment_data = self._prepare_payment_moves()
        if self.partner_id:
            if not self.credit_account:
                raise UserError(_("You have to Add an Account For this Customer."))
            for data in payment_data[0]['line_ids']:
                if data[2]['debit'] == 0:
                    data[2]['account_id'] = self.credit_account.id

            # Custom part ------------------------ end
            moves = AccountMove.create(payment_data)
            moves.filtered(lambda move: move.journal_id.post_at != 'bank_rec').post()

            # Update the state / move before performing any reconciliation.
            move_name = self._get_move_name_transfer_separator().join(moves.mapped('name'))
            self.write({'state': 'posted', 'move_name': move_name})

            if self.payment_type in ('inbound', 'outbound'):

                # ==== 'inbound' / 'outbound' ====
                if self.invoice_ids:
                    # for inv in self.invoice_ids:
                    (moves[0] + self.invoice_ids).line_ids \
                        .filtered(
                        lambda line: not line.reconciled and line.account_id == self.destination_account_id and not (
                                line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label)) \
                        .reconcile()
            elif self.payment_type == 'transfer':
                # ==== 'transfer' ====
                moves.mapped('line_ids') \
                    .filtered(lambda line: line.account_id == self.company_id.transfer_account_id) \
                    .reconcile()

        return True

    # if invoice exists. And there are some extra amount. It will add another journal line which is credit account.
    # And substract extra amount from main credit account and make adjustment
    def post_payment_amount(self):
        AccountMove = self.env['account.move'].with_context(default_type='entry')
        if not self.name:
            if self.payment_type == 'transfer':
                sequence_code = 'account.payment.transfer'
            else:
                if self.partner_type == 'customer':
                    if self.payment_type == 'inbound':
                        sequence_code = 'account.payment.customer.invoice'
                    if self.payment_type == 'outbound':
                        sequence_code = 'account.payment.customer.refund'
                if self.partner_type == 'supplier':
                    if self.payment_type == 'inbound':
                        sequence_code = 'account.payment.supplier.refund'
                    if self.payment_type == 'outbound':
                        sequence_code = 'account.payment.supplier.invoice'
            self.name = self.env['ir.sequence'].next_by_code(sequence_code, sequence_date=self.payment_date)
            if not self.name and self.payment_type != 'transfer':
                raise UserError(_("You have to define a sequence for %s in your company.") % (sequence_code,))
        # Custom part ------------------------ start
        # Getting invoice line data's, and add another credit account line for extra amount
        payment_data = self._prepare_payment_moves()
        if not self.credit_account:
            raise UserError(_("You have to Add an Account For this Customer."))
        for data in payment_data[0]['line_ids']:
            if not self.allow_discount:
                amount = data[2]['credit']
                final_amount = amount - self.extra_amount
                if data[2]['debit'] == 0:
                    data[2]['credit'] = final_amount
            else:
                #### after applying discount if there is extra amount it will add as a advance payment
                amount = data[2]['debit']
                final_amount = amount + self.extra_amount
                if data[2]['credit'] == 0 and 'CUST' in data[2]['name']:
                    data[2]['debit'] = final_amount

        payment_data[0]['line_ids'].append(
            (0, 0, {
                'debit': 0,
                'credit': self.extra_amount,
                'currency_id': False,
                'partner_id': self.partner_id.id,
                'account_id': self.credit_account.id,
                'payment_id': self.id,
            }),
        )
        # Custom part ------------------------ end
        moves = AccountMove.create(payment_data)
        moves.ref = self.name
        moves.filtered(lambda move: move.journal_id.post_at != 'bank_rec').post()

        # Update the state / move before performing any reconciliation.
        move_name = self._get_move_name_transfer_separator().join(moves.mapped('name'))
        self.write({'state': 'posted', 'move_name': move_name})

        if self.payment_type in ('inbound', 'outbound'):
            # ==== 'inbound' / 'outbound' ====
            if self.invoice_ids:
                (moves[0] + self.invoice_ids).line_ids \
                    .filtered(
                    lambda line: not line.reconciled and line.account_id == self.destination_account_id and not (
                            line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label)) \
                    .reconcile()
        elif self.payment_type == 'transfer':
            # ==== 'transfer' ====
            moves.mapped('line_ids') \
                .filtered(lambda line: line.account_id == self.company_id.transfer_account_id) \
                .reconcile()

        return True

    # def create_journal(self,res,move_id):
    #     invoice_line = []
    #     moveLineData = {
    #         'account_id': res.journal_id.default_debit_account_id.id,
    #         'debit': res.amount,
    #         'credit': 0,
    #         'partner_id': self.partner_id.id,
    #         'account_internal_type': 'liquidity',
    #         'reconciled': False,
    #     }
    #     invoice_line.append((0, 0, moveLineData))
    #     moveLineData1 = {
    #         'account_id': res.journal_id.default_credit_account_id.id,
    #         'debit': 0,
    #         'credit': res.amount,
    #         'partner_id': res.partner_id.id,
    #         'account_internal_type': 'receivable',
    #         'reconciled': True,
    #     }
    #     invoice_line.append((0, 0, moveLineData1))
    #     inv_data = res.env['account.move'].create({
    #         'invoice_origin': '',
    #         'partner_id': res.partner_id.id,
    #         'invoice_date_due': date.today(),
    #         'type': 'entry',
    #         'line_ids': invoice_line
    #     })
    #     # credit_move_id= ''
    #     # for data in inv_data.line_ids:
    #     #     credit_move_id = data.id
    #     # invoice_line_id = self.env['account.move.line'].search([('move_id', '=', move_id), ('account_internal_type', '=', 'receivable')],limit=1)
    #     # reconcile_data = res.env['account.partial.reconcile'].create({
    #     #     'debit_move_id': invoice_line_id.id,
    #     #     'credit_move_id': credit_move_id,
    #     #     'amount':res.amount,
    #     # })
    #     inv_data.post()
    #
    # def create_extra_amount_journal(self,res):
    #     invoice_line = []
    #     moveLineData = {
    #         'account_id': res.journal_id.default_debit_account_id.id,
    #         'debit': res.extra_amount,
    #         'credit': 0,
    #         'partner_id': self.partner_id.id
    #     }
    #     invoice_line.append((0, 0, moveLineData))
    #     moveLineData1 = {
    #         'account_id': res.credit_account.id,
    #         'debit': 0,
    #         'credit': res.extra_amount,
    #         'partner_id': res.partner_id.id
    #     }
    #     invoice_line.append((0, 0, moveLineData1))
    #     inv_data = res.env['account.move'].create({
    #         'invoice_origin': '',
    #         'partner_id': res.partner_id.id,
    #         'invoice_date_due': date.today(),
    #         'type': 'entry',
    #         'line_ids': invoice_line
    #     })
    #     inv_data.post()

    @api.onchange('amount')
    def _onchange_payment_amount_distribution(self):
        pay_amt = self.amount
        if self.payment_line_ids:

            amount_residual = 0
            if pay_amt >= 0:
                for rec in self.payment_line_ids:
                    amount_residual += rec.due_amount
                    if pay_amt > rec.due_amount:
                        rec.amount = rec.due_amount
                        pay_amt = pay_amt - rec.due_amount
                    else:
                        rec.amount = pay_amt
                        pay_amt = 0
                move_id = self.env.context.get('active_id')
                if not move_id:
                    if self.amount > amount_residual:
                        amount = self.amount - amount_residual
                        self.extra_amount = amount
                    else:
                        self.extra_amount = 0.00

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        self.update({
            'payment_line_ids': None,
            'extra_amount': 0,
        })
        if self.partner_type == 'customer':
            type = 'out_invoice'
        else:
            type = 'in_invoice'

        move_id = self.env.context.get('active_id')
        if not move_id:
            invoice_ids = self.env['account.move'].search(
                [('invoice_payment_state', '=', 'not_paid'), ('partner_id', '=', self.partner_id.id),
                 ('state', '=', 'posted'), ('type', '=', type)], order='id asc')
            invoice_line = []
            if invoice_ids:
                for rec in invoice_ids:
                    moveLineData = {
                        'move_id': rec.id,
                        'total_amount': rec.amount_total,
                        'due_amount': rec.amount_residual,
                        'paid_amount': rec.payment_amount,
                        'partner_id': self.partner_id.id,
                    }
                    invoice_line.append((0, 0, moveLineData))
                self.update({
                    'payment_line_ids': invoice_line,
                })

                if self.amount > 0:
                    pay_amt = self.amount
                    amount_residual = 0
                    if pay_amt >= 0:
                        for rec in self.payment_line_ids:
                            amount_residual += rec.due_amount
                            if pay_amt > rec.due_amount:
                                rec.amount = rec.due_amount
                                pay_amt = pay_amt - rec.due_amount
                            else:
                                rec.amount = pay_amt
                                pay_amt = 0
                        if self.amount > amount_residual:
                            amount = self.amount - amount_residual
                            self.extra_amount = amount
                        else:
                            self.extra_amount = 0.00

    def post(self):
        res = super(AccountPayment, self).post()
        self._validate_amount()
        account_move_line = self.env['account.move.line'].search([('payment_id', '=', self.id)], limit=1)
        account_move_line.move_id.ref = self.name
        return res

    def post_payment(self):
        res = self.post_for_discount()
        return res

    def custom_post(self, payment_amounts, customer_payment):
        AccountMove = self.env['account.move'].with_context(default_type='entry')
        for rec in self:

            if rec.state != 'draft':
                raise UserError(_("Only a draft payment can be posted."))

            if any(inv.state != 'posted' for inv in rec.invoice_ids):
                raise ValidationError(_("The payment cannot be processed because the invoice is not open!"))

            # keep the name in case of a payment reset to draft
            if not rec.name:
                # Use the right sequence to set the name
                if rec.payment_type == 'transfer':
                    sequence_code = 'account.payment.transfer'
                else:
                    if rec.partner_type == 'customer':
                        if rec.payment_type == 'inbound':
                            sequence_code = 'account.payment.customer.invoice'
                        if rec.payment_type == 'outbound':
                            sequence_code = 'account.payment.customer.refund'
                    if rec.partner_type == 'supplier':
                        if rec.payment_type == 'inbound':
                            sequence_code = 'account.payment.supplier.refund'
                        if rec.payment_type == 'outbound':
                            sequence_code = 'account.payment.supplier.invoice'
                rec.name = self.env['ir.sequence'].next_by_code(sequence_code, sequence_date=rec.payment_date)
                if not rec.name and rec.payment_type != 'transfer':
                    raise UserError(_("You have to define a sequence for %s in your company.") % (sequence_code,))

            moves = AccountMove.create(rec._prepare_payment_moves())
            moves.ref = self.name
            moves.filtered(lambda move: move.journal_id.post_at != 'bank_rec').post()

            # Update the state / move before performing any reconciliation.
            move_name = self._get_move_name_transfer_separator().join(moves.mapped('name'))
            rec.write({'state': 'posted', 'move_name': move_name})

            if rec.payment_type in ('inbound', 'outbound'):
                # ==== 'inbound' / 'outbound' ====
                if rec.invoice_ids:
                    (moves[0] + rec.invoice_ids).line_ids \
                        .filtered(
                        lambda line: not line.reconciled and line.account_id == rec.destination_account_id and not (
                                line.account_id == line.payment_id.writeoff_account_id and line.name == line.payment_id.writeoff_label)) \
                        .custom_reconcile(payment_amounts, customer_payment)
            elif rec.payment_type == 'transfer':
                # ==== 'transfer' ====
                moves.mapped('line_ids') \
                    .filtered(lambda line: line.account_id == rec.company_id.transfer_account_id) \
                    .custom_reconcile(payment_amounts, customer_payment)

        return True
