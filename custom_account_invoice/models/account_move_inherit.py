from odoo import models, fields,api,_
from odoo.exceptions import AccessError, UserError


class AccountMoveInheritCustomAccountInvoice(models.Model):
    _inherit = "account.move"
    _description = "Account Move (Invoice) Inherited"

    payment_amount = fields.Monetary(string='Payment Amount', compute='_compute_payment_amount', currency_field='company_currency_id')
    total_price_amount = fields.Monetary(string='Total Amount', compute='_compute_total_price_amount', currency_field='company_currency_id')
    total_discount_amount = fields.Monetary(string='Total Discount', compute='_compute_total_discount_amount', currency_field='company_currency_id')
    partner_code = fields.Char(related='partner_id.partner_code')
    payment_count = fields.Integer(compute='_compute_payment_count', string='Payment Count')
    courier_service_id = fields.Many2one('res.partner', string='Courier', domain=[('is_courier', '=', True)])
    other_cost_reference = fields.Char(string='Other Cost Reference')
    courier_payment_type = fields.Selection([
        ('bank', 'Bank'),
        ('cash', 'Cash'),
        ('bkash', 'bKash'),
        ('nagad', 'Nagad'),
        ('posm', 'POS Machine'),
        ('due', 'Due'),
        ('condition', 'Condition')
    ], string='Courier Payment Type', readonly=True, copy=False, index=True)
    is_checked_acc = fields.Boolean(string='Check Account', tracking=True, store=True)
    customer_reference_id = fields.Many2one('res.users', string='Customer Reference')
    
    @api.model
    def create(self, vals):
        res = super(AccountMoveInheritCustomAccountInvoice, self).create(vals)
        for rec in res.invoice_line_ids:
            multiply = rec.net_amount * rec.discount
            net_total = multiply / 100
            rec.discount_amount = net_total
        return res

    def write(self, vals):
        res = super(AccountMoveInheritCustomAccountInvoice, self).write(vals)
        for rec in self.invoice_line_ids:
            multiply = rec.net_amount * rec.discount
            net_total = multiply / 100
            rec.discount_amount = net_total
        return res

    @api.onchange('invoice_line_ids')
    def _onchange_discount_amount(self):
        for rec in self:
            discount_amount = 0
            net_amount = 0
            for data in rec.invoice_line_ids:
                discount_amount += data.discount_amount
                net_amount += data.net_amount
            rec.total_discount_amount = discount_amount
            rec.total_price_amount = net_amount

    def action_checked_account(self):
        self.is_checked_acc = True

    def _compute_payment_amount(self):
        for rec in self:
            rec.payment_amount = rec.amount_total_signed - rec.amount_residual_signed

    def _compute_total_price_amount(self):
        for rec in self:
            net_amount = 0
            if rec.invoice_line_ids:
                for data in rec.invoice_line_ids:
                    net_amount += data.net_amount
                    rec.total_price_amount = net_amount
            else:
                rec.total_price_amount = 0

    def _compute_total_discount_amount(self):
        for rec in self:
            discount_amount = 0
            if rec.invoice_line_ids:
                for data in rec.invoice_line_ids:
                    discount_amount += data.discount_amount
                    rec.total_discount_amount = discount_amount
            else:
                rec.total_discount_amount = 0

    def _compute_payment_count(self):
        all_cheque = self.env['account.payment'].search([('invoice_ids', 'in', self.id)])
        total_cheue = len(all_cheque)
        self.payment_count = total_cheue

    def get_outstanding_invoice(self):
        account_move_obj = self.env['account.move'].search([('state', '=', 'posted'),
                                                            ('invoice_payment_state', '!=', 'paid'),
                                                            ('type', '=', 'out_invoice')])
        outstanding_invoice = []
        for rec in account_move_obj:
            if rec.invoice_has_outstanding == True:
                outstanding_invoice.append(rec.id)

        action_vals = {
            'name': _('Outstanding Invoices'),
            'domain': [('id', 'in', outstanding_invoice)],
            'res_model': 'account.move',
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        return action_vals

    def get_outstanding_bill(self):
        account_move_obj = self.env['account.move'].search([('state', '=', 'posted'),
                                                            ('invoice_payment_state', '!=', 'paid'),
                                                            ('type', '=', 'in_invoice')])
        outstanding_bill = []
        for rec in account_move_obj:
            if rec.invoice_has_outstanding == True:
                outstanding_bill.append(rec.id)

        action_vals = {
            'name': _('Outstanding Bills'),
            'domain': [('id', 'in', outstanding_bill)],
            'res_model': 'account.move',
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'context': {
                'outstanding': 'outstanding',
            }
        }
        return action_vals


class AccountMoveLineInheritCustomAccountInvoice(models.Model):
    _inherit = "account.move.line"
    _description = "Account Move Line Inherit"

    balance = fields.Monetary(string='Payment Amount', compute='_compute_balance', currency_field='company_currency_id')
    # discount_amount = fields.Float(string='Disc. Amount', default=0.0, digits=(16, 2), store=True)
    discount_amount = fields.Float(string='Disc. Amount',)
    discount_amount_prct = fields.Float(string='Disc. Amount')
    net_amount = fields.Float(string='Net Total', compute='_compute_net_amount', store=True)
    discount = fields.Float(string='Discount (%)', digits=(16, 5))
    customer_reference_id = fields.Many2one('res.users', string='Customer Reference')

    def _compute_balance(self):
        for rec in self:
            rec.balance = rec.debit - rec.credit

    @api.depends('quantity', 'price_unit')
    def _compute_net_amount(self):
        for rec in self:
            multiply = rec.quantity * rec.price_unit
            rec.net_amount = multiply
            rec.discount_amount_prct = multiply

    @api.onchange('discount_amount')
    def _onchange_discount_amount_line(self):
        for rec in self:
            if rec.discount_amount:
                if rec.discount_amount > rec.net_amount:
                    raise UserError(
                        _("Discount can't be greater than Total Amount.")
                    )
                multiply = rec.discount_amount / rec.net_amount
                net_total = multiply * 100
                rec.discount = net_total

    @api.onchange('discount')
    def _onchange_discount(self):
        for rec in self:
            if rec.discount:
                multiply = rec.net_amount * rec.discount
                net_total = multiply / 100
                rec.discount_amount = net_total

