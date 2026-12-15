
import datetime
from odoo import fields, models, api, _
from itertools import groupby
from calendar import monthrange
from odoo.exceptions import ValidationError
from odoo import fields, models, api, _
# from datetime import datetime
from itertools import groupby

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class POLCReportWizard(models.TransientModel):
    _name = "po.lc.report.wizard"
    _description = "PO LC Report Wizard"

    file_data = fields.Binary('Po Lc Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)

    def date_constrains(self, start_date, end_date):
        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def po_lc_report_pdf(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]

        # get data from sql
        data = self.purchase_lc_report_sql(start_date, end_date)

        return self.env.ref(
            'custom_purchase_order_lc.po_pc_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def po_lc_report_excel(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]

        data = self.purchase_lc_report_sql(start_date, end_date)

        # file_name = "Employee Salary Sheet (%s - %s).xlsx" % (data['month'], data['year'])
        file_name = "Po Lc Report.xlsx"
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        # main header formatting
        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()

        # column header formatting
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('left')
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('center')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format3.set_align('right')
        format3.set_border()

        # body formatting
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('left')
        format4.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format5.set_align('center')
        format5.set_border()
        format6 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format6.set_align('right')
        format6.set_border()
        format7 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format7.set_border()
        format7.set_align('center')

        sheet = workbook.add_worksheet('Po Lc Report')

        sheet.merge_range(0, 0, 0, 16, "Purchase Order LC Report", format0)
        sheet.merge_range(1, 0, 1, 16, "Period: {0} to {1}".format(start_date,end_date), format0)

        sheet.merge_range(2, 13, 2 , 16, 'Shipment', format7)
        sheet.merge_range(2, 17, 2 , 20, 'Arrival', format7)
        sheet.merge_range(2, 21, 2 , 24, 'Warehouse Receive', format7)

        sheet.write(3, 0, 'SL NO', format1)
        sheet.write(3, 1, 'LC NO', format1)
        sheet.write(3, 2, ' PO NO', format1)
        sheet.write(3, 3, 'SUPPLIER NAME & ADDRESS', format1)
        sheet.write(3, 4, 'PO DATE', format1)
        sheet.write(3, 5, 'PO VALUE', format1)
        # sheet.write(3, 2, 'Joining Date', format2)

        sheet.write(3, 6, 'LC ISSUE BANK', format1)
        sheet.write(3, 7, 'LC OPENING DATE', format1)
        sheet.write(3, 8, 'LC VALUE', format1)

        sheet.write(3, 9, 'ITEM NAME', format1)
        sheet.write(3, 10, 'LC PAYMENT DATE', format1)
        sheet.write(3, 11, 'LC MARGIN', format1)
        sheet.write(3, 12, 'PAYABLE AMOUNT', format1)
        sheet.write(3, 13, 'SHIPMENT DATE', format1)
        sheet.write(3, 14, 'SHIPMENT AMOUNT', format1)
        sheet.write(3, 15, 'SHIPMENT QTY', format1)
        sheet.write(3, 16, 'SHIPMENT REMARKS', format1)
        sheet.write(3, 17, 'SHIPMENT ARRIVAL DATE', format1)
        sheet.write(3, 18, 'SHIPMENT ARRIVAL AMOUNT', format1)
        sheet.write(3, 19, 'SHIPMENT ARRIVAL QTY', format1)
        sheet.write(3, 20, 'SHIPMENT ARRIVAL REMARKS', format1)
        sheet.write(3, 21, 'WAREHOUSE RECEIVED DATE', format1)
        sheet.write(3, 22, 'WAREHOUSE RECEIVED AMOUNT', format1)
        sheet.write(3, 23, 'WAREHOUSE RECEIVED QTY', format1)
        sheet.write(3, 24, 'WAREHOUSE RECEIVED REMARKS', format1)

        row = 4
        col = 0
        sl_no = 1

        for rec in data['csr']:
            lc_obj = self.env['purchase.order.lc'].browse(rec['id'])
            bank_info = ''
            if rec['branch']:
                bank_info += rec['branch']
            if rec['bank']:
                bank_info = bank_info + ',' + rec['bank']
            if len(lc_obj.lc_line_shipment_ids) > 1:
                sheet.merge_range(row, col, row + (len(lc_obj.lc_line_shipment_ids) - 1), col, sl_no, format5)
                sheet.merge_range(row, col+1, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+1, rec['lc_no'], format5)
                sheet.merge_range(row, col+2, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+2, rec['po_name'], format5)
                sheet.merge_range(row, col+3, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+3, rec['vendor_address'], format5)
                sheet.merge_range(row, col+4, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+4, str(rec['date_order']), format5)
                sheet.merge_range(row, col+5, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+5, rec['amount_total'], format6)
                sheet.merge_range(row, col+6, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+6, bank_info, format5)
                sheet.merge_range(row, col+7, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+7, datetime.datetime.strptime(str(rec['lc_opening_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                sheet.merge_range(row, col + 8, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 8, rec['lc_value'], format6)
                sheet.merge_range(row, col + 9, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 9, rec['item_name'], format5)
                sheet.merge_range(row, col+10, row + (len(lc_obj.lc_line_shipment_ids) - 1), col+10, datetime.datetime.strptime(str(rec['lc_payment_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                sheet.merge_range(row, col + 11, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 11, rec['lc_margin'], format6)
                sheet.merge_range(row, col + 12, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 12, rec['payable_amount'], format6)
            else:
                sheet.write(row, col, sl_no, format5)
                sheet.write(row, col + 1, rec['lc_no'], format5)
                sheet.write(row, col + 2, rec['po_name'], format5)
                sheet.write(row, col + 3, rec['vendor_address'], format5)
                sheet.write(row, col + 4, str(rec['date_order']), format5)
                sheet.write(row, col + 5, rec['amount_total'], format6)
                sheet.write(row, col + 6, bank_info,format5)
                # sheet.write(row, col + 7, rec['lc_opening_date'], format5)
                sheet.write(row, col + 7, datetime.datetime.strptime(str(rec['lc_opening_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                sheet.write(row, col + 8, rec['lc_value'], format6)
                sheet.write(row, col + 9, rec['item_name'], format5)
                sheet.write(row, col + 10, datetime.datetime.strptime(str(rec['lc_payment_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                sheet.write(row, col + 11, rec['lc_margin'], format6)
                sheet.write(row, col + 12, rec['payable_amount'], format6)
            
            
            # col = 13
            if lc_obj.lc_line_shipment_ids:
                for ship_data in lc_obj.lc_line_shipment_ids:
                    sheet.write(row, col + 13, datetime.datetime.strptime(str(ship_data['shipment_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                    sheet.write(row, col + 14, ship_data['shipment_amount'], format6)
                    sheet.write(row, col + 15, ship_data['shipment_qty'], format6)
                    sheet.write(row, col + 16, ship_data['shipment_note'], format6)
                    
                    arrival_obj = self.env['purchase.order.lc.line.arrival'].sudo().search([('shipment_id', '=', ship_data['id'])], limit=1)
                    arrival_date = ''
                    arrival_amt = ''
                    arrival_qty = ''
                    arrival_note = ''
                    if arrival_obj:
                        arrival_date = datetime.datetime.strptime(str(arrival_obj['shipment_arrival_date']), '%Y-%m-%d').strftime('%d-%b-%Y')
                        arrival_amt = arrival_obj['shipment_arrival_amount']
                        arrival_qty = arrival_obj['shipment_arrival_qty']
                        arrival_note = arrival_obj['shipment_arrival_note']                    
                    sheet.write(row, col + 17, arrival_date, format5)
                    sheet.write(row, col + 18, arrival_amt, format6)
                    sheet.write(row, col + 19, arrival_qty, format6)
                    sheet.write(row, col + 20, arrival_note, format6)
                    
                    received_obj = self.env['purchase.order.lc.line.received'].sudo().search([('shipment_id', '=', ship_data['id'])], limit=1)
                    received_date = ''
                    received_amt = ''
                    received_qty = ''
                    received_note = ''
                    if received_obj:
                        received_date = datetime.datetime.strptime(str(received_obj['warehouse_received_date']), '%Y-%m-%d').strftime('%d-%b-%Y')
                        received_amt = received_obj['warehouse_received_amount']
                        received_qty = received_obj['warehouse_received_qty']
                        received_note = received_obj['warehouse_received_note']                        
                    sheet.write(row, col + 21, received_date, format5)
                    sheet.write(row, col + 22, received_amt, format6)
                    sheet.write(row, col + 23, received_qty, format6)
                    sheet.write(row, col + 24, received_note, format6)
                    
                    row = row + 1
            else:
                row = row + 1
            sl_no = sl_no+1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Po lc Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=po.lc.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def purchase_lc_report_sql(self, start_date, end_date):
        self.env.cr.execute("""select polc.*, rp.name, rp.street, rp.street2, rp.city,bb.name branch,ba.name bank,
                              st.name as state, rc.name as country, po.name as po_name
                              from purchase_order_lc polc 
                              left join res_partner rp on rp.id = polc.vendor_id 
                              left join res_country_state st on st.id = rp.state_id 
                              left join res_country rc on rc.id = rp.country_id 
                              left join purchase_order po on po.id = polc.po_id 
                              left join cheque_book_bank_branch bb on bb.id = polc.bank_branch_id 
                              left join cheque_book_bank ba on ba.id = polc.bank_id 
                              where DATE(polc.create_date) between '{0}' and '{1}' and polc.state != 'cancel'
                               """.format(start_date, end_date))
        lc_list = self.env.cr.dictfetchall()
        #print(lc_list)

        data = {
            'model': 'po.lc.report.wizard',
            'form': self.read()[0],
            'csr': lc_list,
            'start_date': start_date,
            'end_date': end_date,
        }
        return data