# -*- coding: utf-8 -*-
import logging
from datetime import date
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from collections import defaultdict

_logger = logging.getLogger(__name__)

MAP_INVOICE_TYPE_PARTNER_TYPE = {
    'out_invoice': 'customer',
    'out_refund': 'customer',
    'out_receipt': 'customer',
    'in_invoice': 'supplier',
    'in_refund': 'supplier',
    'in_receipt': 'supplier',
}


class AccountCustomRegisterPayment(models.TransientModel):
    _name = 'account.custom.payment.register'
    _description = 'Register Payment'

    payment_date = fields.Date(required=True, default=fields.Date.context_today)
    journal_id = fields.Many2one('account.journal', required=True, domain=[('type', 'in', ('bank', 'cash'))])
    payment_method_id = fields.Many2one('account.payment.method', string='Payment Method Type', required=True,
                                        help="Manual: Get paid by cash, check or any other method outside of Odoo.\n"
                                        "Electronic: Get paid automatically through a payment acquirer by requesting a transaction on a card saved by the customer when buying or subscribing online (payment token).\n"
                                        "Check: Pay bill by check and print it from Odoo.\n"
                                        "Batch Deposit: Encase several customer checks at once by generating a batch deposit to submit to your bank. When encoding the bank statement in Odoo, you are suggested to reconcile the transaction with the batch deposit.To enable batch deposit, module account_batch_payment must be installed.\n"
                                        "SEPA Credit Transfer: Pay bill from a SEPA Credit Transfer file you submit to your bank. To enable sepa credit transfer, module account_sepa must be installed ")
    invoice_ids = fields.Many2many('account.move', 'account_invoice_custom_payment_rel_transient', 'payment_id', 'invoice_id', string="Invoices", copy=False, readonly=True)
    group_payment = fields.Boolean(help="Only one payment will be created by partner (bank)/ currency.", default=True)
    company_id = fields.Many2one('res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string='Company Currency',
        readonly=True, store=True,
        help='Utility field to express amount currency')
    total_invoice_amount = fields.Monetary(string='Total', currency_field="company_currency_id", compute='_compute_total_invoice_amount')
    payment_amount = fields.Monetary(string='Payment Amount', currency_field="company_currency_id")
    partner_id = fields.Many2one('res.partner', string='Partner')
    partner_balance_amt = fields.Float(string="Balance", related="partner_id.due_amount")
    invoice_type = fields.Selection([
        ('out_invoice', 'Customer Invoice'),
        ('in_invoice', 'Vendor Bill'),
    ], string='Invoice Type')
    register_line_ids = fields.One2many('account.payment.register.line', 'account_payment_register_id', string='Lines')
    is_initial = fields.Boolean(string='Is Initial?', default=False)
    remarks = fields.Text(string="Remarks")
    extra_amount = fields.Float(string='Extra Amount')
    credit_account = fields.Many2one('account.account', string="Credit Account", domain=[('internal_type', 'in', ('payable','receivable'))])

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        for record in self:
            # If the onchange is not getting triggered for the first time, add the open invoices against the partner
            if not record.is_initial:
                if record.partner_id:
                    invoice_ids = self.env['account.move'].search([
                        ('partner_id', '=', record.partner_id.id),
                        ('type', '=', record.invoice_type),
                        ('state', '=', 'posted'),
                        ('invoice_payment_state', '=', 'not_paid'),
                    ], order='invoice_date_due, date')
                    line_values = []
                    for each_move in invoice_ids:
                        values = (0, 0, {
                            'move_id': each_move.id,
                            'amount_payment': 0.0,
                            'partner_id': each_move.partner_id.id,
                        })
                        line_values.append(values)
                    # Write the new values after unlinking existing lines
                    record.register_line_ids.unlink()
                    record.write({
                        'register_line_ids': line_values,
                        'group_payment': True,
                    })
                else:
                    record.register_line_ids.unlink()
                    record.write({
                        'partner_id': False,
                        'is_initial': False,
                        'group_payment': False,
                    })
            # onchange is getting triggered for the first time, so add the invoices in context to the lines
            else:
                record.is_initial = False
                active_ids = self._context.get('active_ids')
                if active_ids:
                    move_ids = self.env['account.move'].search([
                        ('id', 'in', active_ids)
                    ], order='invoice_date_due, date')
                    line_values = []
                    for each_move in move_ids:
                        values = (0, 0, {
                            'move_id': each_move.id,
                            'amount_payment': 0.0,
                            'partner_id': each_move.partner_id.id,
                        })
                        line_values.append(values)
                    record.register_line_ids = line_values

    @api.depends('register_line_ids.amount_payment')
    def _compute_total_invoice_amount(self):
        for record in self:
            total_invoice_amount = 0
            for each_line in record.register_line_ids:
                total_invoice_amount += each_line.amount_payment
            record.total_invoice_amount = total_invoice_amount

    @api.model
    def default_get(self, fields):
        rec = super(AccountCustomRegisterPayment, self).default_get(fields)
        active_ids = self._context.get('active_ids')
        if not active_ids:
            return rec
        # Set is_initial as true to not trigger onchange changes for the first time.
        rec['is_initial'] = True
        invoices = self.env['account.move'].browse(active_ids)
        partner_ids = invoices.mapped('partner_id')
        # Set group payment as false if invoices with different partners are selected
        if len(partner_ids) > 1:
            rec['group_payment'] = False
        else:
            rec['partner_id'] = partner_ids.id
            default_invoice_type = self._context.get('default_invoice_type')
            if default_invoice_type == 'out_invoice':
                rec['credit_account'] = partner_ids.customer_advance_account_id.id
            else:
                rec['credit_account'] = partner_ids.vendor_advance_account_id.id
        # Check all invoices are open
        if any(invoice.state != 'posted' or invoice.invoice_payment_state != 'not_paid' or not invoice.is_invoice() for invoice in invoices):
            raise UserError(_("You can only register payments for open invoices"))
        # Check all invoices are inbound or all invoices are outbound
        outbound_list = [invoice.is_outbound() for invoice in invoices]
        first_outbound = invoices[0].is_outbound()
        if any(x != first_outbound for x in outbound_list):
            raise UserError(_("You can only register at the same time for payment that are all inbound or all outbound"))
        if any(inv.company_id != invoices[0].company_id for inv in invoices):
            raise UserError(_("You can only register at the same time for payment that are all from the same company"))
        # Check the destination account is the same
        destination_account = invoices.line_ids.filtered(lambda line: line.account_internal_type in ('receivable', 'payable')).mapped('account_id')
        if len(destination_account) > 1:
            raise UserError(_('There is more than one receivable/payable account in the concerned invoices. You cannot group payments in that case.'))
        if 'invoice_ids' not in rec:
            rec['invoice_ids'] = [(6, 0, invoices.ids)]
        if 'journal_id' not in rec:
            rec['journal_id'] = self.env['account.journal'].search([('company_id', '=', self.env.company.id), ('type', 'in', ('bank', 'cash'))], limit=1).id
        if 'payment_method_id' not in rec:
            if invoices[0].is_inbound():
                domain = [('payment_type', '=', 'inbound')]
            else:
                domain = [('payment_type', '=', 'outbound')]
            rec['payment_method_id'] = self.env['account.payment.method'].search(domain, limit=1).id
        return rec

    @api.onchange('journal_id', 'invoice_ids')
    def _onchange_journal(self):
        active_ids = self._context.get('active_ids')
        invoices = self.env['account.move'].browse(active_ids)
        if self.journal_id and invoices:
            if invoices[0].is_inbound():
                domain_payment = [('payment_type', '=', 'inbound'), ('id', 'in', self.journal_id.inbound_payment_method_ids.ids)]
            else:
                domain_payment = [('payment_type', '=', 'outbound'), ('id', 'in', self.journal_id.outbound_payment_method_ids.ids)]
            domain_journal = [('type', 'in', ('bank', 'cash')), ('company_id', '=', invoices[0].company_id.id)]
            return {'domain': {'payment_method_id': domain_payment, 'journal_id': domain_journal}}
        return {}

    def _prepare_communication(self, invoices):
        return " ".join(i.invoice_payment_ref or i.ref or i.name for i in invoices)

    def _prepare_payment_vals(self, invoices):
        amount = self.env['account.payment']._compute_payment_amount(invoices, invoices[0].currency_id, self.journal_id, self.payment_date)
        # If grouped payment, find the move ids

        if self.group_payment:
            invoice_ids = []
            for each_line in self.register_line_ids:
                invoice_ids.append(each_line.move_id.id)
            values = {
                'journal_id': self.journal_id.id,
                'extra_amount': self.extra_amount,
                'credit_account': self.credit_account.id,
                'remarks': self.remarks,
                'payment_method_id': self.payment_method_id.id,
                'payment_date': self.payment_date,
                'communication': self._prepare_communication(invoices),
                'invoice_ids': [(6, 0, invoice_ids)],
                'payment_type': ('inbound' if amount > 0 else 'outbound'),
                'amount': self.total_invoice_amount + self.extra_amount,
                'currency_id': invoices[0].currency_id.id,
                'partner_id': invoices[0].commercial_partner_id.id,
                'partner_type': MAP_INVOICE_TYPE_PARTNER_TYPE[invoices[0].type],
                'partner_bank_account_id': invoices[0].invoice_partner_bank_id.id,
            }
        else:
            values = {
                'journal_id': self.journal_id.id,
                'extra_amount': 0.0,
                'credit_account': self.credit_account.id,
                'remarks': self.remarks,
                'payment_method_id': self.payment_method_id.id,
                'payment_date': self.payment_date,
                'communication': self._prepare_communication(invoices),
                'invoice_ids': [(6, 0, invoices.ids)],
                'payment_type': ('inbound' if amount > 0 else 'outbound'),
                'amount': self.register_line_ids.filtered(lambda x : x.move_id == invoices[0]).amount_payment,
                'currency_id': invoices[0].currency_id.id,
                'partner_id': invoices[0].commercial_partner_id.id,
                'partner_type': MAP_INVOICE_TYPE_PARTNER_TYPE[invoices[0].type],
                'partner_bank_account_id': invoices[0].invoice_partner_bank_id.id,
            }
        return values

    def _get_payment_group_key(self, invoice):
        return (invoice.commercial_partner_id, invoice.currency_id, invoice.invoice_partner_bank_id, MAP_INVOICE_TYPE_PARTNER_TYPE[invoice.type])

    def get_payments_vals(self):
        grouped = defaultdict(lambda: self.env["account.move"])
        for inv in self.invoice_ids:
            if self.group_payment:
                grouped[self._get_payment_group_key(inv)] += inv
            else:
                grouped[inv.id] += inv
        return [self._prepare_payment_vals(invoices) for invoices in grouped.values()]

    def _prepare_payment_line_vals(self, payment):
        """Carry the wizard's per-invoice allocation onto the draft payment."""
        line_vals = []
        for line in self.register_line_ids:
            if line.move_id not in payment.invoice_ids:
                continue
            line_vals.append((0, 0, {
                'move_id': line.move_id.id,
                'amount': line.amount_payment,
                'total_amount': line.move_id.amount_total,
                'due_amount': line.move_id.amount_residual,
                'paid_amount': line.move_id.payment_amount,
            }))
        return line_vals

    def create_payments(self):
        selected_move_ids = []
        partner_ids = self.register_line_ids.mapped('move_id.partner_id.id')
        if len(partner_ids) > 1 and self.group_payment:
            raise UserError(_("You can't group payments when invoices with different partners are selected!"))
        for each_record in self.register_line_ids:
            if each_record.move_id.id in selected_move_ids:
                raise UserError(_("You can't select an invoice/bill multiple times!"))
            else:
                selected_move_ids.append(each_record.move_id.id)
        if not self.register_line_ids:
            raise UserError(_("No Invoices selected!"))
        currency_ids = self.register_line_ids.mapped('move_id.currency_id.id')
        if len(currency_ids) > 1 or currency_ids[0] != self.env.company.currency_id.id:
            raise UserError(_("Sorry! We do not support multi currency as of now!"))
        move_ids = self.register_line_ids.mapped('move_id')
        if any(inv.company_id != move_ids[0].company_id for inv in move_ids):
            raise UserError(_("You can only register at the same time for payment that are all from the same company"))
        move_types = set(self.register_line_ids.mapped('move_id.type'))
        if len(move_types) > 1 or self.invoice_type not in move_types:
            raise UserError(_("You can only register at the same time for payment that are all inbound or all outbound"))
        if self.payment_amount <= 0:
            raise ValidationError(_("Payment amount cannot be less than or equal to zero."))
        Payment = self.env['account.payment']
        payments = Payment.create(self.get_payments_vals())
        # Payments stay in draft: allocation and posting happen on final approval.
        for payment in payments:
            payment.payment_line_ids = self._prepare_payment_line_vals(payment)

        action_vals = {
            'name': _('Payments'),
            'domain': [('id', 'in', payments.ids)],
            'res_model': 'account.payment',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(payments) == 1:
            action_vals.update({'res_id': payments[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals

    def create_journal(self):
        amount_payment = 0
        for rec in self.register_line_ids:
            amount_payment += rec.amount_payment
        invoice_line = []
        moveLineData = {
            'account_id': self.journal_id.default_debit_account_id.id,
            'debit': self.extra_amount,
            'credit': 0,
            'partner_id': self.partner_id.id,
        }
        invoice_line.append((0, 0, moveLineData))
        moveLineData1 = {
            'account_id': self.credit_account.id,
            'debit': 0,
            'credit': self.extra_amount,
            'partner_id': self.partner_id.id,
        }
        invoice_line.append((0, 0, moveLineData1))
        inv_data = self.env['account.move'].create({
            'invoice_origin': '',
            'partner_id': self.partner_id.id,
            'invoice_date_due': date.today(),
            'type': 'entry',
            'journal_id': self.journal_id.id,
            'line_ids': invoice_line
        })
        inv_data.post()

    @api.onchange('payment_amount')
    def _onchange_payment_amount_distribution(self):
        pay_amt = self.payment_amount
        amount_residual = 0
        if pay_amt >= 0:
            for rec in self.register_line_ids:
                amount_residual += rec.amount_residual
                if pay_amt > rec.amount_residual:
                    rec.amount_payment = rec.amount_residual
                    pay_amt = pay_amt - rec.amount_residual
                else:
                    rec.amount_payment = pay_amt
                    pay_amt = 0
            if self.payment_amount > amount_residual:
                amount = self.payment_amount - amount_residual
                self.extra_amount = amount
            else:
                self.extra_amount = 0.00


class AccountPaymentRegisterLine(models.TransientModel):
    _name = 'account.payment.register.line'
    _description = 'Account Payment Register Line'

    account_payment_register_id = fields.Many2one('account.custom.payment.register', string='Register ID')
    move_id = fields.Many2one('account.move', string='Invoice/Bill', required=True)
    company_currency_id = fields.Many2one(related='account_payment_register_id.company_currency_id', string='Company Currency',
        readonly=True, store=True,
        help='Utility field to express amount currency')
    amount_total = fields.Monetary(string='Amount Total', compute='_compute_amount_total_residual', currency_field='company_currency_id')
    amount_residual = fields.Monetary(string='Amount Due', compute='_compute_amount_total_residual', currency_field='company_currency_id')
    amount_payment = fields.Monetary(string='Payment Amount', currency_field='company_currency_id')
    partner_id = fields.Many2one('res.partner', string='Partner', related='move_id.partner_id')
    payment_method_id = fields.Many2one(related='account_payment_register_id.payment_method_id')

    @api.depends('move_id')
    def _compute_amount_total_residual(self):
        for record in self:
            if record.move_id:
                record.write({
                    'amount_total': record.move_id.amount_total,
                    'amount_residual': record.move_id.amount_residual
                })
            else:
                record.write({
                    'amount_total': 0.0,
                    'amount_residual': 0.0
                })

    @api.onchange('move_id')
    def _onchange_move_id(self):
        for record in self:
            if record.account_payment_register_id.partner_id and record.move_id:
                if record.partner_id != record.account_payment_register_id.partner_id:
                    raise UserError(_("You can't select invoices/bills with different partners!"))
            selected_move_ids = []
            for each_record in self.account_payment_register_id.register_line_ids:
                if each_record.move_id.id in selected_move_ids:
                    raise UserError(_("You can't select an invoice/bill multiple times!"))
                else:
                    selected_move_ids.append(each_record.move_id.id)


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def action_custom_register_payment(self):
        active_ids = self.env.context.get('active_ids')
        if not active_ids:
            return ''
        move_ids = self.env['account.move'].search([
            ('id', 'in', active_ids)
        ])
        partner_id = move_ids.mapped('partner_id')
        if not (all(x == partner_id[0] for x in partner_id)):
            raise UserError(_("Required to choose same partner!"))
        type = move_ids.mapped('type')
        if not (all(x == type[0] for x in type)):
            raise UserError(_("You can only select customer invoice or vendor bill at a time!"))
        context = self.env.context
        if move_ids[0].type == 'out_invoice':
            context['default_invoice_type'] = 'out_invoice'
        elif move_ids[0].type == 'in_invoice':
            context['default_invoice_type'] = 'in_invoice'
        context['default_company_id'] = self.env.company.id
        context['default_company_currency_id'] = self.env.company.currency_id.id
        return {
            'name': _('Multi-Invoice Payment'),
            'res_model': 'account.custom.payment.register',
            'view_mode': 'form',
            'view_id': self.env.ref('custom_multi_invoice_payment.view_account_custom_payment_form_multi').id,
            'context': context,
            'target': 'new',
            'type': 'ir.actions.act_window',
        }
