import datetime
from io import BytesIO
from odoo import fields, models, _
import datetime


class CustomerLedger(models.TransientModel):
    _name = "date.wise.customer.ledger.report.wizard"
    _description = "Date Wise Customer Ledger"

    from_date = fields.Date(string='From Date', default=datetime.datetime.today())
    to_date = fields.Date(string='To Date', default=datetime.datetime.today())
    customer = fields.Many2one('res.partner', string='Customer', domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")

    def date_wise_customer_ledger_pdf(self):
        # get data from sql
        data = self.date_wise_customer_ledger_sql()
        return self.env.ref('custom_sale.date_wise_customer_ledger_report_tmpl').with_context(landscape=False).report_action(self, data=data)

    def date_wise_customer_ledger_excel(self):
        # get data from sql
        data = self.date_wise_customer_ledger_sql()
        return self.env.ref(
            'custom_sale.date_wise_xlsx_customer_ledger_report_tmpl').with_context().report_action(self,
                                                                                               data=data)

    def date_wise_customer_ledger_sql(self):
        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        customer = self._context.get('customer', None)

        fromDate = str(from_date)
        fromDateStr = "'" + fromDate + "'"

        toDate = str(to_date)
        toDateStr = "'" + toDate + "'"

        # ------------- opening balance
        opening_balance = 0
        op_balance_sql = """SELECT COALESCE(sum(inv_net_amt),0) as inv_amt, COALESCE(sum(payment_net_amt),0) as payment_amt, (COALESCE(sum(inv_net_amt),0) - COALESCE(sum(payment_net_amt),0)) as op_balance
                                FROM(

                                    SELECT (inv_amt-inv_ret_amt) as inv_net_amt, 0 as payment_net_amt
                                    FROM(
                                                SELECT
                                                    CASE
                                                        WHEN type = 'out_invoice' THEN COALESCE(SUM(amount_total), 0) ELSE 0
                                                    END AS inv_amt,
                                                    CASE
                                                        WHEN type = 'out_refund' THEN COALESCE(SUM(amount_total), 0) ELSE 0
                                                    END AS inv_ret_amt
                                                FROM
                                                    account_move
                                                WHERE
                                                    state = 'posted'
                                                    and type in ('out_invoice','out_refund') 
                                                    and invoice_date < '%s'
                                                    and partner_id = %s
                                                GROUP BY
                                                    type
                                    ) tbl1                                    
                                    UNION ALL                                    
                                    SELECT 0 as inv_net_amt,(in_amt-out_amt) as payment_net_amt
                                    FROM(
                                                SELECT
                                                    CASE
                                                        WHEN payment_type = 'inbound' THEN COALESCE(SUM(amount), 0) ELSE 0
                                                    END AS in_amt,
                                                    CASE
                                                        WHEN payment_type = 'outbound' THEN COALESCE(SUM(amount), 0) ELSE 0
                                                    END AS out_amt
                                                FROM
                                                    account_payment
                                                WHERE
                                                    state = 'posted'
                                                    and partner_type = 'customer'
                                                    and payment_type in ('inbound','outbound')                
                                                    and payment_date < '%s'
                                                    and partner_id = %s
                                                GROUP BY
                                                    payment_type
                                    ) tbl2
                                ) tbl3""" % (from_date, customer, from_date, customer)

        self.env.cr.execute(op_balance_sql)
        op_balance_result = self.env.cr.dictfetchall()
        if op_balance_result:
            opening_balance = float(op_balance_result[0]['op_balance'])
        # 1st query for all direct invoice/bill
        # 2nd query for customer payment
        # 3rd query for payment/advance from day book
        self._cr.execute(('''SELECT invoice_date as invoice_date, type, COALESCE(debit,0) as debit, COALESCE(credit,0) as credit, partner as partner 
                                FROM(
                                    SELECT invoice_date,debit as debit, credit as credit, type, '' as partner 
                                    FROM(
                                        SELECT m.date as invoice_date, aj.name as type,
                                        CASE WHEN m.type  in ('out_invoice','in_refund') THEN COALESCE(m.amount_total, 0) ELSE 0 END AS debit,
                                        CASE WHEN m.type in ('out_refund','in_invoice') THEN COALESCE(m.amount_total, 0) ELSE 0 END AS credit
                                        FROM account_move m
                                        JOIN account_journal aj ON (aj.id=m.journal_id)
                                        WHERE state = 'posted'
                                        and m.type in ('out_invoice','out_refund','in_invoice','in_refund') 
                                        and m.date >= %s
                                        and m.date <= %s
                                        and m.partner_id = %s
                                    )
									tbl1
                                    UNION ALL
                                    SELECT invoice_date, debit as debit, credit as credit, payment_type as type , partner_type as partner 
                                    FROM(
                                        SELECT ap.payment_date as invoice_date, aj.name as payment_type, ap.partner_type,
                                        CASE  WHEN ap.payment_type = 'outbound' THEN COALESCE(ap.amount, 0) ELSE 0 END AS debit,
                                        CASE WHEN ap.payment_type = 'inbound' THEN COALESCE(ap.amount, 0) ELSE 0 END AS credit
                                        FROM account_payment ap
                                        JOIN account_journal aj ON (aj.id=ap.journal_id)
                                        WHERE state = 'posted'
                                        and ap.partner_type in ('customer','supplier')  
                                        and ap.payment_type in ('inbound','outbound')                  
                                        and ap.payment_date >= %s
                                        and ap.payment_date <= %s
                                        and ap.partner_id = %s
                                    ) tbl2
                                    UNION ALL
                                    SELECT invoice_date, debit as debit, credit as credit, type as type , type as partner 
                                    FROM(
                                        SELECT aj.name as type, m.partner_id,m.date as invoice_date,
                                        CASE WHEN m.type  in ('entry') and aat.type  in ('payable') THEN COALESCE(l.debit, 0) ELSE 0 END AS debit,
                                        CASE WHEN m.type in ('entry') and aat.type  in ('receivable') THEN COALESCE(l.credit, 0) ELSE 0 END AS credit
                                        FROM account_move_line l 
                                        JOIN account_move m ON (l.move_id=m.id)
                                        JOIN account_journal aj ON (aj.id=m.journal_id)
                                        join account_account aa ON (l.account_id=aa.id)
                                        join account_account_type aat ON (aa.user_type_id=aat.id)
                                        where aj.code not in ('STJ')  and m.type in ('entry')  and aat.type in ('payable','receivable')
                                        and m.date >= %s
                                        and m.date <= %s
                                        and m.partner_id = %s and l.payment_id is null
                                    ) tbl3
                                ) tbl4
								ORDER BY invoice_date asc  ''') % (fromDateStr, toDateStr,customer, fromDateStr, toDateStr,customer, fromDateStr, toDateStr,customer))
        sql_result = self.env.cr.dictfetchall()
        print(sql_result)
        customer_invs_list= []
        total_debit = 0
        total_credit = 0
        last_balance = opening_balance
        for data in sql_result:
            balance = data['debit'] - data['credit']
            last_final_balance = balance + last_balance
            last_balance = last_final_balance
            # type = ''
            # if data['type'] == 'out_invoice':
            #     type = 'Invoice'
            # if data['type'] == 'in_invoice':
            #     type = 'Bill'
            # if data['type'] == 'outbound':
            #     type = 'Bill Payment'
            # if data['type'] == 'inbound':
            #     type = 'Invoice Payment'
            # if data['type'] == 'in_refund':
            #     type = 'Bill Refund'
            # if data['type'] == 'out_refund':
            #     type = 'Invoice Refund'
            # if data['type'] == 'payable':
            #     type = 'Payable'
            # if data['type'] == 'receivable':
            #     type = 'Receivable'
            # if data['type'] == 'outbound' and data['partner'] == 'customer':
            #     type = 'Invoice Payment Refund'
            # if data['type'] == 'inbound' and data['partner'] == 'supplier':
            #     type = 'Bill Payment Refund'
            vals = {
                'date': data['invoice_date'],
                'debit': data['debit'],
                'credit': data['credit'],
                'type': data['type'],
                'balance': data['debit'] - data['credit'],
                'closing_balance': last_final_balance
            }
            total_debit += data['debit']
            total_credit += data['credit']
            customer_invs_list.append(vals)
        total_balance = total_debit - total_credit
        partner_info = self.env['res.partner'].browse(customer)
        cus_name = partner_info.name
        data = {
            'model': 'sale.order',
            'form': self.read()[0],
            'csr': customer_invs_list,
            'cus_name': cus_name,
            'total_debit': total_debit,
            'total_credit': total_credit,
            'total_balance': total_balance,
            'opening_balance': opening_balance,
            'closing_balance': last_balance,
            'from_date': datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
        }

        return data


class CustomerLedgerReportXlsx(models.AbstractModel):
    _name = 'report.custom_sale.date_wise_ledger_xlsx_report'
    _description = 'report.custom_sale.date_wise_ledger_xlsx_report'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        file_pointer = BytesIO()
        main_data = data['csr']
        from_date = data['from_date']
        to_date = data['to_date']
        customer = data['cus_name']
        total_debit = data['total_debit']
        total_credit = data['total_credit']
        total_balance = data['total_balance']
        closing_balance = data['closing_balance']
        opening_balance = data['opening_balance']

        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('center')
        format1.set_text_wrap()
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format2.set_align('left')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'right'})
        format3.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format5.set_border()
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format4.set_align('left')
        format4.set_border()

        sheet = workbook.add_worksheet('Customer Ledger Report')

        # start_date = data['start_date']
        # end_date = data['end_date']

        sheet.merge_range(0, 0, 1, 11, 'Date Wise Customer Ledger Report'+" ("+from_date +" To "+ to_date+ ")", format0)
        sheet.merge_range(2, 0, 2, 11, customer, format0)
        sheet.merge_range(3, 0, 3, 1, 'Date', format1)
        sheet.merge_range(3, 2, 3, 3, 'Type', format1)
        sheet.merge_range(3, 4, 3, 5, 'Debit', format1)
        sheet.merge_range(3, 6, 3, 7, 'Credit', format1)
        sheet.merge_range(3, 8, 3, 9, 'Balance', format1)
        sheet.merge_range(3, 10, 3, 11, 'Closing Balance', format1)
        sheet.merge_range(4, 0, 4, 11, 'Opening Balance '+ str(opening_balance), format3)

        row = 5
        col = 0
        for rec in main_data:
            sheet.merge_range(row, col, row, col + 1, rec['date'], format2)
            sheet.merge_range(row, col + 2, row, col + 3, rec['type'], format2)
            if rec['debit'] != 0:
                sheet.merge_range(row, col + 4, row, col + 5, '{0:,.2f}'.format(rec['debit']), format3)
            else:
                sheet.merge_range(row, col + 4, row, col + 5, 0.0, format3)
            if rec['credit'] != 0:
                sheet.merge_range(row, col + 6, row, col + 7, '{0:,.2f}'.format(rec['credit']), format3)
            else:
                sheet.merge_range(row, col + 6, row, col + 7, 0.0, format3)

            sheet.merge_range(row, col + 8, row, col + 9, '{0:,.2f}'.format(rec['balance']), format3)
            sheet.merge_range(row, col + 10, row, col + 11, '{0:,.2f}'.format(rec['closing_balance']), format3)
            row = row + 1

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 3, 'Total', format5)
        sheet.merge_range(final_row, final_col + 4, final_row, final_col + 5, '{0:,.2f}'.format(total_debit), format5)
        sheet.merge_range(final_row, final_col + 6, final_row, final_col + 7, '{0:,.2f}'.format(total_credit), format5)
        sheet.merge_range(final_row, final_col + 8, final_row, final_col + 9, '{0:,.2f}'.format(total_balance), format5)
        sheet.merge_range(final_row, final_col + 10, final_row, final_col + 11, '{0:,.2f}'.format(closing_balance), format5)