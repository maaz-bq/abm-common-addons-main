from odoo import fields, models, api, _, exceptions
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime, timedelta
from itertools import groupby
import pytz

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class CrmAndProjectStatusReportWizard(models.TransientModel):
    _name = "crm.and.project.status.report.wizard"
    _description = "crm.and.project.status.report.wizard"

    file_data = fields.Binary('CRM And Project Status')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date', default=fields.Date.context_today)
    # customer_id = fields.Date(string='Customer', default=fields.Date.context_today)
    partner_id = fields.Many2one('res.users', string='Customer')
    # representative_id = fields.Many2one('hr.employee', string='Representative')

    @api.constrains('from_date', 'to_date')
    def date_constrains(self):
        if self.to_date < self.from_date:
            raise ValidationError(_('From date cannot be less than the to date.'))

    def crm_and_project_status_pdf(self):
        from_date = self.from_date
        to_date = self.to_date
        partner_id = self.partner_id

        # get data from sql
        # data = self.customer_visit_statement_sql(from_date, to_date, partner_id)

        return self.env.ref(
            'custom_crm_common.crm_and_project_status_report_id').with_context(landscape=True).report_action(self)

    def crm_and_project_status_excel(self):
        from_date = self.from_date
        to_date = self.to_date
        partner_id = self.partner_id
        #
        # # get data from sql
        data = self.crm_and_project_status_sql(from_date, to_date, partner_id)

        file_name = "CRM And Project Status Report.xlsx"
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
        format6 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format6.set_align('right')
        format6.set_border()

        # grand total formatting
        format7 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format7.set_border()
        format8 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True})
        format8.set_border()
        format9 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format9.set_border()

        sheet = workbook.add_worksheet('CRM And Project Status Report')

        sheet.merge_range(0, 0, 1, 68, "CRM And Project Status Report", format0)
        # sheet.merge_range(2, 0, 2, 8, "From Date: %s" % datetime.strptime(str(data['form']['from_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format1)
        sheet.merge_range(2, 0, 2, 14, "Visit / Query", format2)
        sheet.write(2, 15, ' ', format1)
        sheet.merge_range(2, 16, 2, 23, "Proposal and Drawing", format2)
        sheet.write(2, 24, ' ', format1)
        sheet.merge_range(2, 25, 2, 34, "Follow Up", format2)
        sheet.write(2, 35, ' ', format1)
        sheet.merge_range(2, 36, 2, 40, "Order", format2)
        sheet.write(2, 41, ' ', format1)
        sheet.merge_range(2, 42, 2, 52, "Projcet / Job", format2)
        sheet.write(2, 53, ' ', format1)
        sheet.merge_range(2, 54, 2, 69, "Bill , Sales and Collection", format2)
        # sheet.write(2, 52, ' ', format1)

        sheet.merge_range(3, 3, 3, 8, "Client Detail / Contact Person", format2)
        sheet.merge_range(3, 9, 3, 14, "Visit /Query Detail", format2)
        sheet.write(3, 15, ' ', format1)
        sheet.merge_range(3, 16, 3, 20, "Proposal", format2)
        sheet.merge_range(3, 21, 3, 23, "Drawing", format2)
        sheet.write(3, 24, ' ', format1)
        sheet.merge_range(3, 25, 3, 33, "Follow Up", format2)
        sheet.write(3, 34, ' ', format1)
        sheet.merge_range(3, 35, 3, 39, "Order", format2)
        sheet.write(3, 40, ' ', format1)
        sheet.merge_range(3, 41, 3, 45, "Civil Work", format2)
        sheet.merge_range(3, 46, 3, 50, "Electromechanical Work", format2)
        sheet.write(3, 51, 'handover', format2)
        sheet.write(3, 54, ' ', format1)
        sheet.merge_range(3, 53, 3, 63, "Bill  and Collection", format2)
        sheet.merge_range(3, 64, 3, 67, "Total Sales Collection", format2)
        sheet.write(3, 68, ' ', format1)


        sheet.merge_range(4, 0, 5, 0, 'Sl No', format2)
        sheet.merge_range(4, 1, 5, 1, 'Employee', format2)
        sheet.merge_range(4, 2, 5, 2, 'Sales Target', format2)
        sheet.merge_range(4, 3, 5, 3, 'Client List', format2)
        sheet.merge_range(4, 4, 5, 4, 'Client Name', format2)
        sheet.merge_range(4, 5, 5, 5, 'Contact Person', format2)
        sheet.merge_range(4, 6, 5, 6, 'Address', format2)
        sheet.merge_range(4, 7, 5, 7, 'Mail Id', format2)
        sheet.merge_range(4, 8, 5, 8, 'Mobile No', format2)
        sheet.merge_range(4, 9, 5, 9, 'Visit Date', format2)
        sheet.merge_range(4, 10, 5, 10, 'Query No', format2)
        sheet.merge_range(4, 11, 5, 11, 'Query Detail', format2)
        sheet.merge_range(4, 12, 5, 12, 'Trading / Project', format2)
        sheet.merge_range(4, 13, 5, 13, 'Segment/ WTP/STP/ETP/Booster/DTW/Swimming Pool', format2)
        sheet.merge_range(4, 14, 5, 14, 'Air Blower/Pump/Equipment', format2)
        sheet.merge_range(4, 15, 5, 15, ' ', format2)
        sheet.merge_range(4, 16, 5, 16, 'List of Query', format2)
        sheet.merge_range(4, 17, 5, 17, 'Query Assign', format2)
        sheet.merge_range(4, 18, 5, 18, 'Query Assign Date', format2)
        sheet.merge_range(4, 19, 5, 19, 'Proposal Status', format2)
        sheet.merge_range(4, 20, 5, 20, 'Proposal Completion Date', format2)
        sheet.merge_range(4, 21, 5, 21, 'Drawing Assign Person', format2)
        sheet.merge_range(4, 22, 5, 22, 'Drawing status', format2)
        sheet.merge_range(4, 23, 5, 23, 'Drawing Date', format2)
        sheet.merge_range(4, 24, 5, 24, ' ', format2)
        sheet.merge_range(4, 25, 5, 25, 'Followup  Over Phone / Physical Visit', format2)
        sheet.merge_range(4, 26, 5, 26, 'Query No', format2)
        sheet.merge_range(4, 27, 5, 27, 'Status of Follow up Feedback by client', format2)
        sheet.merge_range(4, 28, 5, 28, 'Date of Follow up', format2)
        sheet.merge_range(4, 29, 5, 29, 'Client Priority ***', format2)
        sheet.merge_range(4, 30, 5, 30, 'Potential Percent', format2)
        sheet.merge_range(4, 31, 5, 31, 'Expected Closing Date', format2)
        sheet.merge_range(4, 32, 5, 32, 'Lost / Pending', format2)
        sheet.merge_range(4, 33, 5, 33, 'Cause of Lost', format2)
        sheet.merge_range(4, 34, 5, 34, 'Cause Detail', format2)
        sheet.merge_range(4, 35, 5, 35, ' ', format2)
        sheet.merge_range(4, 36, 5, 36, 'Order Status', format2)
        sheet.merge_range(4, 37, 5, 37, 'Order Date', format2)
        sheet.merge_range(4, 38, 5, 38, 'Order Value', format2)
        sheet.merge_range(4, 39, 5, 39, 'Delivery Date as per Order', format2)
        sheet.merge_range(4, 40, 5, 40, 'Work Completion Date as per Order', format2)
        sheet.merge_range(4, 41, 5, 41, ' ', format2)
        sheet.merge_range(4, 42, 5, 42, 'Assign Drawing Person', format2)
        sheet.merge_range(4, 43, 5, 43, 'Civil Shop drawing Date ', format2)
        sheet.merge_range(4, 44, 5, 44, 'Civil Work Starting Date ', format2)
        sheet.merge_range(4, 45, 5, 45, 'Civil Work Percent ', format2)
        sheet.merge_range(4, 46, 5, 46, 'Civil Work Completion Date', format2)
        sheet.merge_range(4, 47, 5, 47, 'Electro mechanical Shop Drawing Date', format2)
        sheet.merge_range(4, 48, 5, 48, 'Assign Project Person', format2)
        sheet.merge_range(4, 49, 5, 49, 'Electro mechanical Work Start Date', format2)
        sheet.merge_range(4, 50, 5, 50, 'Electro mechanical Work Completion Percent', format2)
        sheet.merge_range(4, 51, 5, 51, 'Electro mechanical Work Completion Date', format2)
        sheet.merge_range(4, 52, 5, 52, 'Handover Date ', format2)
        sheet.merge_range(4, 53, 5, 53, ' ', format2)
        sheet.merge_range(4, 54, 5, 54, 'Query No', format2)
        sheet.merge_range(4, 55, 5, 55, 'Order Value ', format2)
        sheet.merge_range(4, 56, 5, 56, 'Partial Bill NO ', format2)
        sheet.merge_range(4, 57, 5, 57, 'Billing Date ', format2)
        sheet.merge_range(4, 58, 5, 58, 'Bill Amount ', format2)
        sheet.merge_range(4, 59, 5, 59, 'Due Day ', format2)
        sheet.merge_range(4, 60, 5, 60, 'Received Amount ', format2)
        sheet.merge_range(4, 61, 5, 61, 'Received Date ', format2)
        sheet.merge_range(4, 62, 5, 62, 'AIT ', format2)
        sheet.merge_range(4, 63, 5, 63, 'AIT Due Day ', format2)
        sheet.merge_range(4, 64, 5, 64, 'AIT Received Date ', format2)
        sheet.merge_range(4, 65, 5, 65, 'Sales BDT ( Partial + Final Bill) ', format2)
        sheet.merge_range(4, 66, 5, 66, 'Target Achieved Uptodate ', format2)
        sheet.merge_range(4, 67, 5, 67, 'Target Acheicve % Upto Date ', format2)
        sheet.merge_range(4, 68, 5, 68, 'Collection BDT (Partial + Final) ', format2)
        sheet.merge_range(4, 69, 5, 69, ' ', format2)

        row = 6
        col = 0
        sl_no = 1

        for line in data['csr']:
            # address = []
            # if line['street']:
            #     address.append(line['street'])
            # if line['street2']:
            #     address.append(line['street'])
            # if line['city']:
            #     address.append(line['city'])

            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, line['employee'], format4)
            col = col + 1
            sheet.write(row, col, line['sales_target'], format4)
            col = col + 1
            sheet.write(row, col, line['name'], format5)
            col = col + 1
            sheet.write(row, col, line['name'], format5)
            col = col + 1
            sheet.write(row, col, line['contact_person'], format5)
            col = col + 1
            sheet.write(row, col, line['address'], format5)
            col = col + 1
            sheet.write(row, col, line['email'], format5)
            col = col + 1
            sheet.write(row, col, line['phone'], format5)
            col = col + 1
            sheet.write(row, col, line['visit_date'], format5)
            col = col + 1
            sheet.write(row, col, line['query_no'], format5)
            col = col + 1
            sheet.write(row, col, line['query_details'], format5)
            col = col + 1
            sheet.write(row, col, line['t_name'], format5)
            col = col + 1
            sheet.write(row, col, line['s_name'], format5)
            col = col + 1
            sheet.write(row, col, line['a_name'], format5)
            col = col + 1
            col = col + 1
            sheet.write(row, col, line['list_of_query'], format5)
            col = col + 1
            sheet.write(row, col, line['query_assign'], format5)
            col = col + 1
            sheet.write(row, col, line['query_assign_date'], format5)
            col = col + 1
            sheet.write(row, col, line['p_name'], format5)
            col = col + 1
            sheet.write(row, col, line['personal_completion_date'], format5)
            col = col + 1
            sheet.write(row, col, line['drawing_assign_person'], format5)
            col = col + 1
            sheet.write(row, col, line['d_name'], format5)
            col = col + 1
            sheet.write(row, col, line['drawing_date'], format5)
            col = col + 1
            col = col + 1
            sheet.write(row, col, line['followup_over_phone'], format5)
            col = col + 1
            sheet.write(row, col, line['query_no'], format5)
            col = col + 1
            sheet.write(row, col, line['ss_name'], format5)
            col = col + 1
            sheet.write(row, col, line['date_of_followup'], format5)
            col = col + 1
            sheet.write(row, col, line['cliant_priority'], format5)
            col = col + 1
            sheet.write(row, col, line['potential_percent'], format5)
            col = col + 1
            sheet.write(row, col, line['expected_closing_date'], format5)
            col = col + 1
            sheet.write(row, col, line['lost_pending'], format5)
            col = col + 1
            sheet.write(row, col, line['cause_of_lost'], format5)
            col = col + 1
            sheet.write(row, col, line['cause_detail'], format5)
            col = col + 1
            # sheet.write(row, col, '{0:,.2f}'.format(line['expected_profit']), format5)
            # col = col + 1
            # sheet.write(row, col, line['expected_products'], format4)
            # col = col + 1
            # sheet.write(row, col, line['details'], format5)
            # col = col + 1
            # sheet.write(row, col, line['location'], format5)
            # col = col + 1
            # if line['check_in']:
            #     check_in = datetime.strptime(str(line['check_in']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            # else:
            #     check_in = None
            # sheet.write(row, col, check_in, format5)
            # col = col + 1
            # if line['check_out']:
            #     check_out = datetime.strptime(str(line['check_out']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            # else:
            #     check_out = None
            # sheet.write(row, col, check_out, format5)
            # col = col + 1
            # sheet.write(row, col, line['representative_name'], format5)
            # col = col + 1
            # if line['att_check_in']:
            #     att_check_in = datetime.strptime(str(line['att_check_in']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            # else:
            #     att_check_in = None
            # sheet.write(row, col, att_check_in, format5)
            # col = col + 1
            # sheet.write(row, col, line['check_in_location'], format5)
            # col = col + 1
            # if line['att_check_out']:
            #     att_check_out = datetime.strptime(str(line['att_check_out']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            # else:
            #     att_check_out = None
            # sheet.write(row, col, att_check_out, format5)
            # col = col + 1
            # sheet.write(row, col, line['check_out_location'], format5)
            # col = col + 1
            # sheet.write(row, col, line['remarks'], format5)

            row = row + 1
            col = 0
            sl_no = sl_no + 1

        # for rec in data['csr']:
        #     lc_obj = self.env['purchase.order.lc'].browse(rec['id'])
        #     bank_info = ''
        #     if rec['branch']:
        #         bank_info += rec['branch']
        #     if rec['bank']:
        #         bank_info = bank_info + ',' + rec['bank']
        #     if len(lc_obj.lc_line_shipment_ids) > 1:
        #         sheet.merge_range(row, col, row + (len(lc_obj.lc_line_shipment_ids) - 1), col, sl_no, format5)
        #         sheet.merge_range(row, col + 1, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 1, rec['lc_no'],
        #                           format5)
        #         sheet.merge_range(row, col + 2, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 2, rec['po_name'],
        #                           format5)
        #         sheet.merge_range(row, col + 3, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 3,
        #                           rec['vendor_address'], format5)
        #         sheet.merge_range(row, col + 4, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 4,
        #                           str(rec['date_order']), format5)
        #         sheet.merge_range(row, col + 5, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 5,
        #                           rec['amount_total'], format6)
        #         sheet.merge_range(row, col + 6, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 6, bank_info,
        #                           format5)
        #         sheet.merge_range(row, col + 7, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 7,
        #                           datetime.datetime.strptime(str(rec['lc_opening_date']), '%Y-%m-%d').strftime(
        #                               '%d-%b-%Y'), format5)
        #         sheet.merge_range(row, col + 8, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 8, rec['lc_value'],
        #                           format6)
        #         sheet.merge_range(row, col + 9, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 9, rec['item_name'],
        #                           format5)
        #         sheet.merge_range(row, col + 10, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 10,
        #                           datetime.datetime.strptime(str(rec['lc_payment_date']), '%Y-%m-%d').strftime(
        #                               '%d-%b-%Y'), format5)
        #         sheet.merge_range(row, col + 11, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 11,
        #                           rec['lc_margin'], format6)
        #         sheet.merge_range(row, col + 12, row + (len(lc_obj.lc_line_shipment_ids) - 1), col + 12,
        #                           rec['payable_amount'], format6)
        #     else:
        #         sheet.write(row, col, sl_no, format5)
        #         sheet.write(row, col + 1, rec['lc_no'], format5)
        #         sheet.write(row, col + 2, rec['po_name'], format5)
        #         sheet.write(row, col + 3, rec['vendor_address'], format5)
        #         sheet.write(row, col + 4, str(rec['date_order']), format5)
        #         sheet.write(row, col + 5, rec['amount_total'], format6)
        #         sheet.write(row, col + 6, bank_info, format5)
        #         # sheet.write(row, col + 7, rec['lc_opening_date'], format5)
        #         sheet.write(row, col + 7,
        #                     datetime.datetime.strptime(str(rec['lc_opening_date']), '%Y-%m-%d').strftime('%d-%b-%Y'),
        #                     format5)
        #         sheet.write(row, col + 8, rec['lc_value'], format6)
        #         sheet.write(row, col + 9, rec['item_name'], format5)
        #         sheet.write(row, col + 10,
        #                     datetime.datetime.strptime(str(rec['lc_payment_date']), '%Y-%m-%d').strftime('%d-%b-%Y'),
        #                     format5)
        #         sheet.write(row, col + 11, rec['lc_margin'], format6)
        #         sheet.write(row, col + 12, rec['payable_amount'], format6)
        #
        #     # col = 13
        #     if lc_obj.lc_line_shipment_ids:
        #         for ship_data in lc_obj.lc_line_shipment_ids:
        #             sheet.write(row, col + 13,
        #                         datetime.datetime.strptime(str(ship_data['shipment_date']), '%Y-%m-%d').strftime(
        #                             '%d-%b-%Y'), format5)
        #             sheet.write(row, col + 14, ship_data['shipment_amount'], format6)
        #             sheet.write(row, col + 15, ship_data['shipment_qty'], format6)
        #             sheet.write(row, col + 16, ship_data['shipment_note'], format6)
        #
        #             arrival_obj = self.env['purchase.order.lc.line.arrival'].sudo().search(
        #                 [('shipment_id', '=', ship_data['id'])], limit=1)
        #             arrival_date = ''
        #             arrival_amt = ''
        #             arrival_qty = ''
        #             arrival_note = ''
        #             if arrival_obj:
        #                 arrival_date = datetime.datetime.strptime(str(arrival_obj['shipment_arrival_date']),
        #                                                           '%Y-%m-%d').strftime('%d-%b-%Y')
        #                 arrival_amt = arrival_obj['shipment_arrival_amount']
        #                 arrival_qty = arrival_obj['shipment_arrival_qty']
        #                 arrival_note = arrival_obj['shipment_arrival_note']
        #             sheet.write(row, col + 17, arrival_date, format5)
        #             sheet.write(row, col + 18, arrival_amt, format6)
        #             sheet.write(row, col + 19, arrival_qty, format6)
        #             sheet.write(row, col + 20, arrival_note, format6)
        #
        #             received_obj = self.env['purchase.order.lc.line.received'].sudo().search(
        #                 [('shipment_id', '=', ship_data['id'])], limit=1)
        #             received_date = ''
        #             received_amt = ''
        #             received_qty = ''
        #             received_note = ''
        #             if received_obj:
        #                 received_date = datetime.datetime.strptime(str(received_obj['warehouse_received_date']),
        #                                                            '%Y-%m-%d').strftime('%d-%b-%Y')
        #                 received_amt = received_obj['warehouse_received_amount']
        #                 received_qty = received_obj['warehouse_received_qty']
        #                 received_note = received_obj['warehouse_received_note']
        #             sheet.write(row, col + 21, received_date, format5)
        #             sheet.write(row, col + 22, received_amt, format6)
        #             sheet.write(row, col + 23, received_qty, format6)
        #             sheet.write(row, col + 24, received_note, format6)
        #
        #             row = row + 1
        #     else:
        #         row = row + 1
        #     sl_no = sl_no + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'CRM And Project Status Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=crm.and.project.status.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def crm_and_project_status_sql(self, from_date, to_date, partner_id):
        partner_filter = ""
        partner_name = "All"

        if partner_id:
            partner_filter = "AND cl.partner_id = %s" % partner_id.id
            partner_name = partner_id.name

        data_sql = """
                    SELECT rp.name AS employee, cl.planned_revenue AS sales_target, rp.name AS client_list, cl.visit_date as visit_date, tl.name as name , tl.email as email,tl.phone as phone,tl.contact_person as contact_person,tl.address as address, cl.visit_date,
                    cl.query_no as query_no,cl.query_details as query_details,tps.name as t_name,sws.name as s_name,aps.name as a_name,cl.list_of_query as list_of_query,cl.query_assign as query_assign,cl.query_assign_date as query_assign_date,pss.name as p_name,cl.personal_completion_date as personal_completion_date,cl.drawing_assign_person,
                    dss.name as d_name,cl.drawing_date as drawing_date,cful.followup_over_phone as followup_over_phone,cl.query_no,cful.followup_feedback as followup_feedback,ss.name as ss_name,cful.date_of_followup as date_of_followup,cful.cliant_priority as cliant_priority,cful.potential_percent as potential_percent,cful.expected_closing_date as expected_closing_date,
                    cful.lost_pending as lost_pending,cful.cause_of_lost as cause_of_lost,cful.cause_detail as cause_detail
                    FROM crm_lead cl
                    LEFT JOIN res_users ru ON cl.user_id = ru.id
                    LEFT JOIN res_partner rp ON ru.partner_id = rp.id
                    LEFT JOIN trading_project_settings tps ON cl.trading_project_id = tps.id
                    LEFT JOIN segment_wtp_settings sws ON cl.segment_wtp_id = sws.id
                    LEFT JOIN airblower_pump_settings aps ON cl.airblower_pump_id = aps.id
                    LEFT JOIN personal_status_settings pss ON cl.personal_status_id = pss.id
                    LEFT JOIN drawing_status_settings dss ON cl.drawing_status_id = dss.id
                    LEFT JOIN crm_follow_up_line cful ON cl.id = cful.crm_lead_id
                    LEFT JOIN status_settings ss ON cful.status_id = ss.id
                    LEFT JOIN ( select rp.id, rp.name, rp.email, rp.phone, rp.contact_person, CONCAT(rp.street, ' ', rp.street2 , ' ', rp.city, ' ', rp.zip) as address
                    FROM crm_lead cl
                    LEFT JOIN res_partner rp ON cl.partner_id = rp.id ) tl ON cl.partner_id = tl.id
                    WHERE DATE(cl.date_open) BETWEEN '{0}' AND '{1}' {2}
                    """.format(from_date, to_date, partner_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        print(data_res)

        data = {
            'model': "crm.and.project.status.report.wizard",
            'form': self.read()[0],
            'csr': data_res,
            'partner_name': partner_name
        }
        return data

