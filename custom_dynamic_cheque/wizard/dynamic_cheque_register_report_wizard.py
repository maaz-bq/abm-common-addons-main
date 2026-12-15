from odoo import fields, models,_
import datetime
from odoo.exceptions import UserError


class PrintChequeRegisterPDFReportWizard(models.TransientModel):
    _name = "dynamic.cheque.register.pdf.report.wizard"
    _description = "Dynamic PDF Report"

    issue_from_date = fields.Date(string="Issued From Date")
    issue_to_date = fields.Date(string="Issued To Date")
    honour_from_date = fields.Date(string="Honour From Date")
    honour_to_date = fields.Date(string="Honour To Date")
    account_no = fields.Char(string="Account Number")

    def dynamic_pdf_report_pdf(self):
        issue_from_date = self.issue_from_date
        issue_to_date = self.issue_to_date
        honour_from_date = self.honour_from_date
        honour_to_date = self.honour_to_date
        account_no = self.account_no

        delta = issue_to_date - issue_from_date

        # comparing date if from date is greater than to date
        if delta.days < 0:
            raise UserError(
                _("From date can't be greater than To Date.")
            )

        # creating search criteria
        search_domain = [('issue_date', '>=', issue_from_date), ('issue_date', '<=', issue_to_date)]
        if honour_from_date:
            search_domain.append(('honour_date', '>=', honour_from_date))
            search_domain.append(('honour_date', '<=', honour_to_date))
        if account_no:
            search_domain.append(('account_no', '=', account_no))
        cheque_info = self.env['cheque.book.account.details'].search(search_domain, order='create_date ASC')

        cheque_list = []
        for data in cheque_info:
            vals = {
                'bank': data.bank_id.name,
                'branch': data.bank_branch_id.name,
                'account_type': data.account_type_id.name,
                'coa': data.cheque_book_account_id.account_id.name,
                'account_number': data.account_no,
                'cheque_number': data.cheque_number,
                'issued_to': data.partner_id.name,
                'amount': data.amount,
                'honour_date': data.honour_date,
                'cheque_date': data.cheque_date,
                'issue_date': data.issue_date,
            }
            cheque_list.append(vals)
        data = {
            'model': "dynamic.cheque.register.pdf.report.wizard",
            'form': self.read()[0],
            'csr': cheque_list,
            'from_date': datetime.datetime.strptime(str(issue_from_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(str(issue_to_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
        }


        # get data from sql
        # data = self.get_report_sql(issue_from_date, issue_to_date)
        return self.env.ref('custom_dynamic_cheque.dynamic_cheque_report').with_context(
            landscape=True).report_action(self, data=data)

    def get_report_sql(self, from_date, to_date):
        fromDate = str(from_date)
        fromDateStr  = "'"+fromDate+"'"

        toDate = str(to_date)
        toDateStr = "'" + toDate + "'"

        self._cr.execute(('''select sm.product_id, pt.name,pp.barcode,sum(pol.price_unit) as list_price,
                            sum(CASE WHEN pol.is_bonus_product = 'true' THEN COALESCE(sm.product_qty, 0) ELSE 0 END) AS bonus_qty,
                            sum(CASE WHEN pol.is_bonus_product = 'false' THEN COALESCE(sm.product_qty, 0) ELSE 0 END) AS qty
                            from stock_picking sp
                            left join stock_move sm on sm.picking_id= sp.id
                            left join purchase_order_line pol on sm.purchase_line_id= pol.id
                            left join stock_picking_type spt on sp.picking_type_id= spt.id
                            left join product_product pp on sm.product_id= pp.id
                            left join product_template pt on pp.product_tmpl_id = pt.id
                            where spt.name='Receipts' and date(sp.date) between %s and %s
                            group by sm.product_id, pt.name,pp.barcode            
                                ''') % (fromDateStr,toDateStr))
        sql_result = self.env.cr.dictfetchall()
        customer_invoice_list = []
        # -----------
        sl = 1
        total_bonus_qty = 0
        total_qty = 0
        total_amount = 0
        for data in sql_result:
            pro_obj = self.env['product.product'].browse(data['product_id'])
            product_name = pro_obj.display_name
            list_price = 0
            if data['list_price'] != None:
                list_price = data['list_price']
            vals = {
                'sl': sl,
                'name': product_name,
                'barcode': data['barcode'],
                'bonus_qty': data['bonus_qty'],
                'qty': data['qty'],
                'price_unit': list_price,
            }
            total_amt = 0
            if data['list_price'] != None:
                total_amt = list_price * (data['qty']+data['bonus_qty'])
            customer_invoice_list.append(vals)
            sl = sl+1
            total_bonus_qty += data['bonus_qty']
            total_qty += data['qty']
            total_amount += total_amt

        data = {
            'model': "stock.mrr.report.wizard",
            'form': self.read()[0],
            'total_bonus_qty': total_bonus_qty,
            'total_qty': total_qty,
            'total_amount': total_amount,
            'csr': customer_invoice_list,
            'from_date': datetime.datetime.strptime(str(from_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(str(to_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
        }
        return data




