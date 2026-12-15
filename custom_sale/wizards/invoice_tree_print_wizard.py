from odoo import models, api, fields


class InvoiceTreePrintWizard(models.TransientModel):
    _name = "invoice.tree.print.wizard"
    _description = "Invoice Tree Print Wizard"

    def print_invoice_tree_report_pdf(self):
        partner_id = self.env.context.get('partner_id')
        data = self.invoice_tree_report_sql(partner_id)
        return self.env.ref('custom_sale.invoice_tree_report_id').with_context(
            landscape=True).report_action(self, data=data)

    def invoice_tree_report_pdf(self, active_id):
        pass

    def invoice_tree_report_sql(self, partner_id):
        # sql query select - invoice_partner_display_name, company_id -> for partner name and company
        sql_query = """
                    SELECT name, invoice_date, invoice_origin, invoice_user_id,
                    invoice_date_due, amount_total_signed, COALESCE(amount_total_signed - amount_residual_signed, 0) as amount_paid_signed, amount_residual_signed, state
                    FROM account_move
                    WHERE partner_id = %s
                    AND type in ('out_invoice', 'out_refund')
                    AND state = 'posted'
                    ORDER BY invoice_date DESC
                       """ % (partner_id)
        self.env.cr.execute(sql_query)
        sql_data = self.env.cr.dictfetchall()
        customer_inv_list = []

        for rec in sql_data:
            vals = {
                'invoice_no': rec['name'],
                # 'customer_name': rec['invoice_partner_display_name'],
                'invoice_date': rec['invoice_date'],
                'source': rec['invoice_origin'],
                'salesperson': self.env['res.users'].browse(rec['invoice_user_id']).name,
                # 'company': self.env['res.company'].browse(rec['company_id']).name,
                'invoice_date_due': rec['invoice_date_due'],
                'amount_total_signed': rec['amount_total_signed'],
                'amount_paid_signed': rec['amount_paid_signed'],
                'amount_residual_signed': rec['amount_residual_signed']
            }
            customer_inv_list.append(vals)

        data = {
            'model': "invoice.tree.print.wizard",
            'form': self.read()[0],
            'csr': customer_inv_list,
            'customer_name': self.env['res.partner'].browse(partner_id).name
        }
        return data