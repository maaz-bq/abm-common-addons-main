# -*- coding: utf-8 -*-

from odoo import api, fields, models, _, exceptions
from num2words import num2words


class AccountMove(models.Model):
    _inherit = "account.move"

    technician_name = fields.Many2one('hr.employee', string='Technician Name', readonly=False)
    payment_type = fields.Char(string='Service Mode')
    service_type = fields.Char(string='Service Type')
    amount_in_words = fields.Char(string='Amount Chargeable (in words)')
    warranty_expiry_date = fields.Date(string='Warranty Expiry Date')
    main_product_ids = fields.One2many('invoice.main.product.line', 'invoice_id', string='Main Product Line', copy=True,
                                       auto_join=True)
    invoice_for = fields.Char(string='Invoice For')
    date_order = fields.Datetime(string='Order Date', help='Order Date')

    @api.model_create_multi
    def create(self, vals_list):
        res = super(AccountMove, self).create(vals_list)
        res.amount_in_words = self.amount_in_words_convert(res.amount_total)

        # if service_order then
        # technician_name, payment_type, service_type, main_product_ids
        so_obj = self.env['sale.order'].sudo()
        so = so_obj.search([('id', '=', res.order_id.id)])
        res.date_order = so.date_order
        res.warranty_expiry_date = so.reference_ss.warranty_expiry_date if so.reference_ss else None
        if so.so_for in ['service_order', 'schedule', 'complain']:
            res.technician_name = so.technician_name.id
            res.payment_type = str(so.payment_type).title() if so.payment_type else None
            res.service_type = str(so.reference_ss.service_type).title() if so.reference_ss else None
            res.invoice_for = so.so_for

            main_product_obj = self.env['invoice.main.product.line'].sudo()

            for product in so.reference_ss.ss_products:
                mp_line_vals = {
                    'invoice_id': res.id,
                    'product': product.product.id,
                    'quantity': product.quantity
                }

                main_product_obj.create(mp_line_vals)

        # set service sell
        if res.technician_name:
            coa_obj = self.env['account.account'].sudo()
            coa = coa_obj.search([('name', '=', 'Service Sales')])

            if len(coa) == 1:
                """
                (Pdb) res.invoice_line_ids
                account.move.line(18520, 18521)
                (Pdb) res.line_ids
                account.move.line(18520, 18521, 18522)
                18522 -> Debtors
                """
                for line in res.invoice_line_ids:
                    line.write({
                        'account_id': coa.id
                    })

            elif len(coa) > 1:
                raise exceptions.ValidationError(
                    _("Chart of Account contains multiple 'Service Sales' account!!!"))
            else:
                raise exceptions.ValidationError(
                    _("Chart of Account does not contain 'Service Sales' account!!!"))

        return res

    def amount_in_words_convert(self, amount):

        amount_word = " ".join(num2words(amount).title().split('-'))

        return "Taka " + amount_word + " Only"


class InvoiceMainProductLine(models.Model):
    _name = "invoice.main.product.line"
    _description = "Invoice Main Product Line"

    invoice_id = fields.Many2one('account.move', string='Main Product Ref', ondelete='cascade', index=True, copy=False)
    product = fields.Many2one('product.product', string='Product Name')
    quantity = fields.Integer(string='Quantity')