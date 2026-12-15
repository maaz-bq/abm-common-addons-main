from odoo import api, fields, models
from num2words import num2words


class dynamic_cheque_template(models.AbstractModel):
    _name = 'report.custom_dynamic_cheque.report_dynamic_check_print'
    _description = "Dynamic Cheque Report Template"

    def get_payment_account_invoice(self, payment_id):
        invoice_ids = self.env['account.move'].search([('id', 'in', payment_id.reconciled_bill_ids.ids)])
        return invoice_ids

    def get_rendom_check_no(self, wizard):
        number_random = wizard.next_check_number
        wizard.payment_id.update({'next_check_number': number_random})
        return number_random

    def get_check_micr_font(self, wizard):
        number_random = wizard.next_check_number
        number_random_str = str(number_random)
        # replaced = re.sub('[0-9]', '#', number_random_str)
        micr_font_str = 'C' + str(number_random_str) + 'C'
        micr_font_strdict = {
            'first_line': micr_font_str,
            'second_line': str(wizard.cheque_format.micr_font)
        }
        return micr_font_strdict

    def get_amount_in_word_line(self, payment_id, cheque_format):
        amount = str("{0:.2f}".format(payment_id.amount))
        split_amount = amount.split(".")
        first_amount_n2w = num2words(split_amount[0], lang=self._context.get('lang'))
        if split_amount[1] != "00":
            first_amount_n2w = first_amount_n2w.replace('point zero', '')
            amount_word = first_amount_n2w + " and " + split_amount[1] + " / 100"
        else:
            first_amount_n2w = first_amount_n2w.replace('point zero', '')
            amount_word = first_amount_n2w
        first_line = (amount_word[0:cheque_format.words_in_fl_line])
        s1 = cheque_format.words_in_fl_line
        s2 = cheque_format.words_in_fl_line + cheque_format.words_in_sc_line
        second_line = (amount_word[s1:s2])
        localdict = {
            'first_line': first_line,
            'second_line': second_line
        }
        return localdict

    def _get_report_values(self, docids, data=None):
        active_ids = data.get('ids')
        wizard_id = data.get('form')[0]
        docids = wizard_id.get('id')
        wizard = self.env['dynamic.cheque.wizard'].browse(docids)
        payment_id = self.env['account.payment'].browse(active_ids)
        return {
            'doc_model': 'dynamic.cheque',
            'cheque_format': wizard.cheque_format,
            'payment_id': payment_id,
            'get_account_invoice': self.get_payment_account_invoice,
            'get_amount_in_word_line': self.get_amount_in_word_line,
            'get_rendom_check_no': self.get_rendom_check_no(wizard),
            'get_check_micr_font': self.get_check_micr_font(wizard),
        }


class report_paperformat(models.Model):
    _inherit = "report.paperformat"

    custom_report = fields.Boolean('Temp Formats', default=False)


# class InheritAccountMove(models.Model):
#     _inherit = "account.move"
#
#     move_type = fields.Selection(selection=[
#         ('entry', 'Journal Entry'),
#         ('out_invoice', 'Customer Invoice'),
#         ('out_refund', 'Customer Credit Note'),
#         ('in_invoice', 'Vendor Bill'),
#         ('in_refund', 'Vendor Credit Note'),
#         ('out_receipt', 'Sales Receipt'),
#         ('in_receipt', 'Purchase Receipt'),
#     ], string='Type', required=True, store=True, index=True, readonly=True, tracking=True,
#         default="entry", change_default=True)
#
#
# class InheritAccountJournal(models.Model):
#     _inherit = "account.journal"
#
#     payment_debit_account_id = fields.Many2one(
#         comodel_name='account.account', check_company=True, copy=False, ondelete='restrict',
#         help="Incoming payments entries triggered by invoices/refunds will be posted on the Outstanding Receipts Account "
#              "and displayed as blue lines in the bank reconciliation widget. During the reconciliation process, concerned "
#              "transactions will be reconciled with entries on the Outstanding Receipts Account instead of the "
#              "receivable account.", string='Outstanding Receipts Account',
#         domain=lambda self: "[('deprecated', '=', False), ('company_id', '=', company_id), \
#                              ('user_type_id.type', 'not in', ('receivable', 'payable')), \
#                              '|', ('user_type_id', '=', %s), ('id', '=', default_account_id)]" % self.env.ref(
#             'account.data_account_type_current_assets').id)


class InheritAccountPayment(models.Model):
    _inherit = "account.payment"

    move_id = fields.Many2one(
        comodel_name='account.move',
        string='Journal Entry', readonly=True, ondelete='cascade',
        check_company=True)

    reconciled_bill_ids = fields.Many2many('account.move', string="Reconciled Bills",
                                           compute='_compute_stat_buttons_from_reconciliation',
                                           help="Invoices whose journal items have been reconciled with these payments.")

    reconciled_bills_count = fields.Integer(string="# Reconciled Bills",
                                            compute="_compute_stat_buttons_from_reconciliation")

    reconciled_statement_ids = fields.Many2many('account.bank.statement', string="Reconciled Statements",
                                                compute='_compute_stat_buttons_from_reconciliation',
                                                help="Statements matched to this payment")

    reconciled_statements_count = fields.Integer(string="# Reconciled Statements",
                                                 compute="_compute_stat_buttons_from_reconciliation")

    @api.depends('move_id.line_ids.matched_debit_ids', 'move_id.line_ids.matched_credit_ids')
    def _compute_stat_buttons_from_reconciliation(self):
        ''' Retrieve the invoices reconciled to the payments through the reconciliation (account.partial.reconcile). '''
        stored_payments = self.filtered('id')
        if not stored_payments:
            self.reconciled_invoice_ids = False
            self.reconciled_invoices_count = 0
            self.reconciled_bill_ids = False
            self.reconciled_bills_count = 0
            self.reconciled_statement_ids = False
            self.reconciled_statements_count = 0
            return

        self.env['account.move'].flush()
        self.env['account.move.line'].flush()
        self.env['account.partial.reconcile'].flush()

        self._cr.execute('''
            SELECT
                payment.id,
                ARRAY_AGG(DISTINCT invoice.id) AS invoice_ids,
                invoice.type
            FROM account_payment payment
            JOIN account_move move ON move.id = payment.move_id
            JOIN account_move_line line ON line.move_id = move.id
            JOIN account_partial_reconcile part ON
                part.debit_move_id = line.id
                OR
                part.credit_move_id = line.id
            JOIN account_move_line counterpart_line ON
                part.debit_move_id = counterpart_line.id
                OR
                part.credit_move_id = counterpart_line.id
            JOIN account_move invoice ON invoice.id = counterpart_line.move_id
            JOIN account_account account ON account.id = line.account_id
            WHERE account.internal_type IN ('receivable', 'payable')
                AND payment.id IN %(payment_ids)s
                AND line.id != counterpart_line.id
                AND invoice.type in ('out_invoice', 'out_refund', 'in_invoice', 'in_refund', 'out_receipt', 'in_receipt')
            GROUP BY payment.id, invoice.type
        ''', {
            'payment_ids': tuple(stored_payments.ids)
        })
        query_res = self._cr.dictfetchall()
        self.reconciled_invoice_ids = self.reconciled_invoices_count = False
        self.reconciled_bill_ids = self.reconciled_bills_count = False
        for res in query_res:
            pay = self.browse(res['id'])
            if res['type'] in self.env['account.move'].get_sale_types(True):
                pay.reconciled_invoice_ids += self.env['account.move'].browse(res.get('invoice_ids', []))
                pay.reconciled_invoices_count = len(res.get('invoice_ids', []))
            else:
                pay.reconciled_bill_ids += self.env['account.move'].browse(res.get('invoice_ids', []))
                pay.reconciled_bills_count = len(res.get('invoice_ids', []))

        self._cr.execute('''
            SELECT
                payment.id,
                ARRAY_AGG(DISTINCT counterpart_line.statement_id) AS statement_ids
            FROM account_payment payment
            JOIN account_move move ON move.id = payment.move_id
            JOIN account_journal journal ON journal.id = move.journal_id
            JOIN account_move_line line ON line.move_id = move.id
            JOIN account_account account ON account.id = line.account_id
            JOIN account_partial_reconcile part ON
                part.debit_move_id = line.id
                OR
                part.credit_move_id = line.id
            JOIN account_move_line counterpart_line ON
                part.debit_move_id = counterpart_line.id
                OR
                part.credit_move_id = counterpart_line.id
            WHERE (account.id = journal.default_debit_account_id OR account.id = journal.default_credit_account_id)
                AND payment.id IN %(payment_ids)s
                AND line.id != counterpart_line.id
                AND counterpart_line.statement_id IS NOT NULL
            GROUP BY payment.id
        ''', {
            'payment_ids': tuple(stored_payments.ids)
        })
        query_res = dict((payment_id, statement_ids) for payment_id, statement_ids in self._cr.fetchall())

        for pay in self:
            statement_ids = query_res.get(pay.id, [])
            pay.reconciled_statement_ids = [(6, 0, statement_ids)]
            pay.reconciled_statements_count = len(statement_ids)

# class InheritAccountMove(models.Model):
#     _inherit = "account.move"
#
#
#     move_type = fields.Selection(selection=[
#             ('entry', 'Journal Entry'),
#             ('out_invoice', 'Customer Invoice'),
#             ('out_refund', 'Customer Credit Note'),
#             ('in_invoice', 'Vendor Bill'),
#             ('in_refund', 'Vendor Credit Note'),
#             ('out_receipt', 'Sales Receipt'),
#             ('in_receipt', 'Purchase Receipt'),
#         ], string='Type', required=True, store=True, index=True, readonly=True, tracking=True,
#         default="entry", change_default=True)
