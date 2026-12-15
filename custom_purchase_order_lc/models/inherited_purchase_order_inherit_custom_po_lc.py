import logging

from odoo import models, fields, api, _, exceptions
from odoo.addons.helper import validator
from odoo.exceptions import UserError, ValidationError
from datetime import date, datetime
from num2words import num2words

_logger = logging.getLogger(__name__)


class InheritedPurchaseOrderCustomPOLc(models.Model):
    _inherit = 'purchase.order'

    po_cost_line_ids = fields.One2many('purchase.order.cost.line', 'po_id', string='COST Line')
    is_other_cost_apply = fields.Boolean(default=False, string="Other Cost Applied?", copy=False)
    is_cost_distribution_apply = fields.Boolean(default=False, string="Cost Distribution Applied?",
                                                copy=False)
    ref_no = fields.Char(string="Reference No.")
    lc_no = fields.Char(string="LC No.")
    partner_id = fields.Many2one('res.partner', string="Vendor")

    po_lc_id = fields.Many2one("purchase.order.lc", string="LC No.", copy=False)
    po_no = fields.Char(related='po_lc_id.po_no')
    bank_id = fields.Many2one('cheque.book.bank', related='po_lc_id.bank_id')
    bank_branch_id = fields.Many2one('cheque.book.bank.branch', related='po_lc_id.bank_branch_id')
    lc_opening_date = fields.Date(related='po_lc_id.lc_opening_date')
    lc_payment_date = fields.Date(related='po_lc_id.lc_payment_date')
    shipment_eta_date = fields.Date(related='po_lc_id.shipment_eta_date')
    shipment_delivery_date = fields.Date(related='po_lc_id.shipment_delivery_date')
    shipment_eta_remarks = fields.Text(related='po_lc_id.shipment_eta_remarks')
    shipment_delivery_remarks = fields.Text(related='po_lc_id.shipment_delivery_remarks')
    po_date = fields.Date(related='po_lc_id.po_date')
    lc_value = fields.Float(related='po_lc_id.lc_value')
    po_value = fields.Float(related='po_lc_id.po_value')
    lc_margin = fields.Float(related='po_lc_id.lc_margin')
    payable_amount = fields.Float(related='po_lc_id.payable_amount')

    def write(self, vals):
        res = super(InheritedPurchaseOrderCustomPOLc, self).write(vals)
        if self.po_cost_line_ids:
            for data in self.po_cost_line_ids:
                if data.total_amount < 1:
                    raise UserError(_("Warning! Po Cost particular Amount Can't be Less Than One."))
        return res

    def amount_to_text(self, amount):
        # return self.currency_id.amount_to_text(amount)
        amount_in_words = "".join(num2words(amount, lang='en_IN').title().replace("-", " ")).replace(",","") + " Taka Only."
        return amount_in_words

    """
        ===== apply other cost ========
        ===== Cost calculation  rules of other cost ========
        qty_after  = internal on-hand (qty > 0)
        qty_in     = line.qty_received
        qty_before = max(qty_after - qty_in, 0)
        previous_cost = product.other_cost * qty_before
        latest_other_cost = new po product other cost
        avg_cost = (previous_cost + latest_other_cost) / qty_after
        ====== JOURNAL =====
        creating a journal where debit account will be product category valuation account id and
        credit account will be particular account id
        it's a stock journal -- it will not hit in ledger
    """

    def action_cost_apply(self):
        # COST_GAP_INSTRUMENT begin
        for line in self.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={po_state=%s, latest_other_cost=%s, qty_received=%s, '
                'line_other_cost=%s, is_cost_distribution_apply=%s} | out={}',
                'before', 'apply_cost', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                self.state, line.latest_other_cost, line.qty_received,
                line.other_cost, self.is_cost_distribution_apply,
            )
        # COST_GAP_INSTRUMENT end
        if self.state not in ('purchase', 'done'):
            raise UserError(
                _("Warning! Purchase should be in confirm state!.")
            )

        if len(self.po_cost_line_ids.vendor_id) < 1:
            raise UserError(
                _("Warning! A vendor is required!.")
            )

        # checking all transfer is done or not
        stock_picking_rows = self.env['stock.picking'].search([('purchase_id', '=', self.id)])
        for data in stock_picking_rows:
            if data.state not in ('done', 'cancel'):
                raise UserError(
                    _("Warning! All transfer is not done yet!.")
                )
        inv_list = []
        for rec in self.invoice_ids:
            inv_list.append(rec.id)

        common_rows = self.env['custom.common.settings'].search([('key', '=', 'particular_bill')], limit=1)
        if common_rows.value == True:
            # creating bill
            for data in self.po_cost_line_ids.vendor_id:
                cost_rows = self.env['purchase.order.cost.line'].search(
                    [('vendor_id', '=', data.id), ('po_id', '=', self.id), ('is_calculate', '=', True)])
                if len(cost_rows) > 0:
                    invoice_line = []
                    reference = ''
                    for rec in cost_rows:
                        if rec.reference != False:
                            if reference == '':
                                reference += rec.reference
                            else:
                                reference += ", " + rec.reference
                        account_id = rec.debit_acc_id
                        if not account_id:
                            raise UserError(
                                _("Warning! Required account in cost line!.")
                            )
                        else:
                            name = self.name + ': ' + rec.product_id.name
                            uomId = rec.product_id.uom_id.id
                            moveLineData = {
                                'name': name,
                                'parent_state': 'draft',
                                'partner_id': data.id,
                                'product_id': rec.product_id.id,
                                'product_uom_id': uomId,
                                'quantity': 1,
                                'account_id': account_id,
                                'price_unit': rec.total_amount,
                                'is_rounding_line': False,
                                'exclude_from_invoice_tab': False,
                                'is_landed_costs_line': False,
                                # todo check if account is not present
                            }
                            invoice_line.append((0, 0, moveLineData))
                    inv_data = self.env['account.move'].create({
                        'state': 'draft',
                        'po_id': self.id,
                        'lc_no': self.lc_no,
                        'po_lc_id': self.po_lc_id.id,
                        'invoice_origin': self.name,
                        'partner_id': data.id,
                        'invoice_date_due': date.today(),
                        'type': 'in_invoice',
                        'name': '/',
                        'currency_id': self.currency_id,
                        'other_cost_reference': reference,
                        'invoice_line_ids': invoice_line,
                        'is_other_cost_bill': True,
                    })
                    inv_list.append(inv_data['id'])
                    self.invoice_ids = [(6, 0, inv_list)]
                    self.invoice_count = len(inv_list)

        # Add landed cost onto the current warehouse other-cost pool.
        # Pool comes from quants (receipt dilutes / new qty at rate 0), so this
        # stays correct whether Apply runs after dilution or on older receipts.
        picking_model = self.env['stock.picking']
        Quant = self.env['stock.quant']
        for line in self.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            quants = Quant.search([
                ('product_id', '=', product.id),
                ('quantity', '>', 0),
                ('location_id.usage', '=', 'internal'),
            ])
            qty_after = sum(quants.mapped('quantity'))
            if qty_after <= 0:
                continue
            pool = sum(q.other_cost_rate * q.quantity for q in quants)
            new_oc = (pool + (line.latest_other_cost or 0.0)) / qty_after
            avg_cost_product = float("{0:.3f}".format(new_oc))
            picking_model._set_product_other_cost(product, avg_cost_product)
            # COST_GAP_INSTRUMENT begin
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={latest_other_cost=%s, qty_after=%s, pool=%s} | '
                'out={avg_cost_product=%s, other=%s}',
                'after_set_other_cost', 'apply_cost', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                line.latest_other_cost, qty_after, pool,
                avg_cost_product, product.other_cost,
            )
            # COST_GAP_INSTRUMENT end
        # stock move other cost update
        for rec in self.picking_ids:
            if rec.state != 'done':
                continue
            for line in rec.move_ids_without_package:
                pol = line.purchase_line_id
                if pol and pol.product_qty:
                    line.other_cost = pol.other_cost / pol.product_qty

        # ******************* ********************** ********************
        # creating a journal where debit account will be product category valuation account id and
        # credit account will be particular account id
        # it's a stock journal-- it will not hit in ledger

        self.env.cr.execute(""" select pt.categ_id, sum(pol.latest_other_cost) from purchase_order_line pol
                                left join product_product pp on pp.id = pol.product_id
                                left join product_template pt on pt.id = pp.product_tmpl_id where pol.order_id = %s and pt.type != 'service'
                                group by pt.categ_id """, [self.id])
        line_list = self.env.cr.fetchall()
        journal_line = []
        total_cr = 0
        for rec in self.po_cost_line_ids:
            if not rec.is_other_cost_apply and rec.is_calculate and self.is_cost_distribution_apply:
                journalLineData = {
                    'account_id': rec.debit_acc_id.id,
                    'debit': 0,
                    'partner_id': rec.vendor_id.id,
                    'credit': float("{0:.2f}".format(rec.total_amount)),
                }
                total_cr += float("{0:.2f}".format(rec.total_amount))
                rec.is_other_cost_apply = True
                journal_line.append((0, 0, journalLineData))
        if journal_line:
            total_dr = 0
            for rec in line_list:
                if rec[1] > 0:
                    account_id = self.env['product.category'].browse(rec[0])
                    if not account_id.property_stock_valuation_account_id:
                        raise UserError(_("Warning! Please set an Account id for Product!."))

                    journalLineData1 = {
                        'account_id': account_id.property_stock_valuation_account_id.id,
                        'partner_id': self.partner_id.id,
                        'debit': float("{0:.2f}".format(rec[1])),
                        'credit': 0,
                    }
                    total_dr += float("{0:.2f}".format(rec[1]))
                    journal_line.append((0, 0, journalLineData1))

            # checking if credit amount is greater than debit amount, than adjust it into 1st debit raw.
            # or ****************
            # checking if debit amount is greater than credit amount, than adjust it into 1st credit raw.
            dr = float("{0:.2f}".format(total_dr))
            cr = float("{0:.2f}".format(total_cr))
            if cr > dr:
                dif = cr-dr
                for rec in journal_line:
                    if rec[2]['debit'] > 0:
                        rec[2]['debit'] += float("{0:.2f}".format(dif))
                        break
            if dr > cr:
                dif = dr-cr
                for rec in journal_line:
                    if rec[2]['credit'] > 0:
                        rec[2]['credit'] += float("{0:.2f}".format(dif))
                        break

            # if round(float("{0:.2f}".format(total_dr))) != round(float("{0:.2f}".format(total_cr))):
            #     msg = "Debit " + str(dr) + " and Credit amount " + str(cr) + " is not same."
            #     raise ValidationError(_(msg))

            journal_id = self.env['account.journal'].search([('code', '=', 'STJ')], limit=1)
            journal_data = self.env['account.move'].create({
                'state': 'draft',
                'invoice_origin': self.name,
                'partner_id': self.partner_id.id,
                'type': 'entry',
                'po_lc_id': self.po_lc_id.id,
                'journal_id': journal_id.id,
                'name': '/',
                'currency_id': self.currency_id.id,
                'line_ids': journal_line,
            })
            journal_data.post()
            self.is_other_cost_apply = True
            self.is_cost_distribution_apply = False
        else:
            raise ValidationError(_('Nothing to apply cost.'))

    # def button_confirm(self):
    #     res = super(InheritedPurchaseOrderCustomPOLc, self).button_confirm()
    #     if self.po_lc_id:
    #         product_names = ''
    #         for rec in self.order_line:
    #             if product_names == '':
    #                 product_names += rec.product_id.name
    #             else:
    #                 product_names += '; '+rec.product_id.name
    #         self.po_lc_id.item_name = product_names
    #         for rec in self.picking_ids:
    #             rec.po_lc_id = self.po_lc_id.id
    #             self.po_lc_id.po_id = self.id
    #     return res

    def button_create_lc(self):
        action_vals = {
            'name': _('Purchase Order LC'),
            'domain': [],
            'res_model': 'purchase.order.lc',
            'view_mode': 'form',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'context': {'po_id': self.id},
        }
        return action_vals
    # @api.constrains('is_other_cost_apply')
    # def _check_exist_product_in_line(self):
    #     for rec in self:
    #         print(rec)
    #         exist_product_list = []
    #         for line in rec.order_line:
    #             if (line.product_id.id and line.is_bonus_product==False) in exist_product_list:
    #                 raise ValidationError(_('Product should be one per line.'))
    #             exist_product_list.append(line.product_id.id)


class PurchaseOrderReportXlsx(models.AbstractModel):
    _name = "report.custom_purchase_order.report_purchaseorder_xlsx"
    _inherit = 'report.report_xlsx.abstract'
    _description = "Purchase Order Report Xlsx"

    def generate_xlsx_report(self, workbook, data, orders):
        for order in orders:
            sheet = workbook.add_worksheet(order.name)

            # main header formatting
            format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
            format0.set_align('center')

            # secondary header formatting
            secondary_head_format = workbook.add_format({'font_size': 11, 'align': 'left', 'bold': True})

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

            sig_format = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
            sig_format.set_top()

            footer_format = workbook.add_format({'font_size': 11, 'align': 'left'})

            name = ''
            partner_name = ''
            partner_address = ''
            partner_mobile = ''
            partner_email = ''

            if order.state == 'draft':
                name = 'Request for Quotation #'
            elif order.state in ['sent', 'to approve', 'purchase', 'done']:
                name = 'Purchase Order #'
            elif order.state == 'cancel':
                name = 'Cancelled Purchase Order #'

            if order.partner_id.name:
                partner_name = order.partner_id.name

            if order.partner_id.street:
                partner_address = partner_address + order.partner_id.street

            if order.partner_id.street2:
                if order.partner_id.street:
                    partner_address = partner_address + ', ' + order.partner_id.street2
                else:
                    partner_address = partner_address + order.partner_id.street2

            if order.partner_id.city:
                if order.partner_id.street or order.partner_id.street2:
                    partner_address = partner_address + ', ' + order.partner_id.city
                else:
                    partner_address = partner_address + order.partner_id.city

            if order.partner_id.zip:
                if order.partner_id.street or order.partner_id.street2 or order.partner_id.city:
                    partner_address = partner_address + ', ' + order.partner_id.zip
                else:
                    partner_address = partner_address + order.partner_id.zip

            sheet.merge_range(0, 0, 2, 11, "%s%s" % (name, order.name), format0)
            sheet.merge_range(4, 0, 4, 5, 'Vendor Name: %s' % partner_name, secondary_head_format)
            sheet.merge_range(5, 0, 5, 5, 'Address: %s' % partner_address, secondary_head_format)
            sheet.merge_range(6, 0, 6, 5, 'Mobile: %s' % partner_mobile, secondary_head_format)
            sheet.merge_range(7, 0, 7, 5, 'Email: %s' % partner_email, secondary_head_format)

            ship_address = ''
            ship_mobile = ''
            ship_email = ''
            bin_no = ''
            tin_no = ''

            if order.picking_type_id.default_location_dest_id.store_address:
                ship_address = order.picking_type_id.default_location_dest_id.store_address

            if order.picking_type_id.default_location_dest_id.mobile:
                ship_mobile = order.picking_type_id.default_location_dest_id.mobile

            if order.picking_type_id.default_location_dest_id.email:
                ship_email = order.picking_type_id.default_location_dest_id.email

            if order.picking_type_id.default_location_dest_id.bin_no:
                bin_no = order.picking_type_id.default_location_dest_id.bin_no

            if order.picking_type_id.default_location_dest_id.tin_no:
                tin_no = order.picking_type_id.default_location_dest_id.tin_no

            sheet.merge_range(4, 6, 4, 11, 'Shipping Address: %s' % ship_address, secondary_head_format)
            if ship_mobile:
                sheet.merge_range(5, 6, 5, 11, 'Mobile: %s' % ship_mobile, secondary_head_format)
            if ship_email:
                sheet.merge_range(6, 6, 6, 11, 'Email: %s' % ship_email, secondary_head_format)
            if bin_no:
                sheet.merge_range(7, 6, 7, 11, 'BIN No.: %s' % bin_no, secondary_head_format)
            if tin_no:
                sheet.merge_range(8, 6, 8, 11, 'TIN No.: %s' % tin_no, secondary_head_format)

            purchase_referal = order.purchase_referal.name if order.purchase_referal.name else ''
            partner_ref = order.partner_ref if order.partner_ref else ''
            date_order = datetime.strptime(str(order.date_order), '%Y-%m-%d %H:%M:%S').strftime(
                '%d-%b-%Y %H:%M:%S') if order.date_order else ''
            requisition_name = order.requisition_id.name if order.requisition_id.name else ''
            merge_requisition_name = order.requisition_merge_id.name if order.requisition_merge_id.name else ''
            usd_rate = order.usd_rate if order.usd_rate else ''
            user_contact_no = self.env.user.employee_ids.mobile_phone if self.env.user.employee_ids.mobile_phone else ''
            dest_address = order.dest_address_id.name if order.dest_address_id.name else ''

            sheet.merge_range(9, 0, 9, 1, 'Purchase Referal:', secondary_head_format)
            sheet.merge_range(10, 0, 10, 1, purchase_referal, secondary_head_format)
            sheet.merge_range(9, 2, 9, 3, 'Reference:', secondary_head_format)
            sheet.merge_range(10, 2, 10, 3, partner_ref, secondary_head_format)
            sheet.merge_range(9, 4, 9, 5, 'Date:', secondary_head_format)
            sheet.merge_range(10, 4, 10, 5, date_order, secondary_head_format)
            if requisition_name != '':
                sheet.merge_range(9, 6, 9, 7, 'Requisition No.:', secondary_head_format)
                sheet.merge_range(10, 6, 10, 7, requisition_name, secondary_head_format)
            if merge_requisition_name != '':
                sheet.merge_range(9, 8, 9, 9, 'Merged Requisition No.:', secondary_head_format)
                sheet.merge_range(10, 8, 10, 9, merge_requisition_name, secondary_head_format)
            if usd_rate != '':
                sheet.merge_range(9, 10, 9, 11, 'USD Rate:', secondary_head_format)
                sheet.merge_range(10, 10, 10, 11, usd_rate, secondary_head_format)

            sheet.merge_range(11, 0, 11, 1, user_contact_no, secondary_head_format)
            sheet.merge_range(11, 4, 11, 5, dest_address, secondary_head_format)

            table_head_row = 13
            table_head_col = 0

            sheet.write(table_head_row, table_head_col, 'Sl.', format2)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Product Description', format1)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Bonus', format2)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Taxes', format3)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Date Req.', format2)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Qty', format3)
            if order.usd_rate:
                table_head_col = table_head_col + 1
                sheet.write(table_head_row, table_head_col, 'Unit USD', format3)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Unit Price', format3)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Other Cost', format3)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Unit Per Cost', format3)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Amount', format3)
            table_head_col = table_head_col + 1
            sheet.write(table_head_row, table_head_col, 'Net Total', format3)
            table_head_col = table_head_col + 1

            current_subtotal = 0
            sl_no = 1
            total_qty = 0.0
            usd_rate = -1

            body_row = 14
            body_col = 0

            for line in order.order_line:
                if self.env.user.has_group('account.group_show_line_subtotals_tax_excluded'):
                    current_subtotal = current_subtotal + line.price_subtotal
                if self.env.user.has_group('account.group_show_line_subtotals_tax_included'):
                    current_subtotal = current_subtotal + line.price_total

                product_info = ''
                if line.product_id.brand and line.product_id.country_id:
                    product_info = '({0}, {1})'.format(line.product_id.brand.name, line.product_id.country_id.name)
                elif line.product_id.brand:
                    product_info = '({0})'.format(line.product_id.brand.name)
                elif line.product_id.country_id:
                    product_info = '({0})'.format(line.product_id.country_id.name)
                if line.name:
                    product_info = '({0})'.format(line.name)

                if not line.display_type:
                    sheet.write(body_row, body_col, sl_no, format5)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, line.product_id.display_name + '\n' + product_info, format4)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, 'Yes' if line.is_bonus_product else '', format5)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, ', '.join(map(lambda x: x.name, line.taxes_id)), format6)
                    body_col = body_col + 1

                    date_planned = datetime.strptime(str(line.date_planned), '%Y-%m-%d %H:%M:%S').strftime(
                        '%d-%b-%Y %H:%M:%S') if order.date_order else ''

                    sheet.write(body_row, body_col, date_planned, format6)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, str(line.product_qty) + ' ' + line.product_uom.name, format6)
                    total_qty = total_qty + line.product_qty

                    if line.usd_price:
                        body_col = body_col + 1
                        sheet.write(body_row, body_col, line.usd_price, format6)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, line.price_unit, format6)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, line.other_cost, format6)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, line.total_unit_price, format6)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, line.price_subtotal, format6)
                    body_col = body_col + 1
                    sheet.write(body_row, body_col, line.net_total, format6)

                    sl_no = sl_no + 1
                    body_col = 0

                if line.display_type == 'line_section':
                    sheet.merge_range(body_row, 0, body_row, 11, line.name, format4)

                    current_section = line
                    current_subtotal = 0

                if line.display_type == 'line_note':
                    sheet.merge_range(body_row, 0, body_row, 11, line.name, format4)

                body_row = body_row + 1

            if usd_rate == -1:
                sheet.merge_range(body_row, 0, body_row, 4, '', format6)
                sheet.write(body_row, 5, round(total_qty, 2), format6)
                sheet.merge_range(body_row, 6, body_row, 10, '', format6)

                body_row = body_row + 2

                sheet.merge_range(body_row, 8, body_row, 9, 'Subtotal', format1)
                sheet.merge_range(body_row + 1, 8, body_row + 1, 9, 'Taxes', format1)
                sheet.merge_range(body_row + 1, 8, body_row + 1, 9, 'Total', format1)

                sheet.write(body_row, 10, order.amount_untaxed, format3)
                sheet.write(body_row + 1, 10, order.amount_tax, format3)
                sheet.write(body_row + 1, 10, order.amount_total, format3)
            else:
                sheet.merge_range(body_row, 0, body_row, 4, '', format6)
                sheet.write(body_row, 5, round(total_qty, 2), format6)
                sheet.merge_range(body_row, 6, body_row, 11, '', format6)

                body_row = body_row + 2

                sheet.merge_range(body_row, 9, body_row, 10, 'Subtotal', format1)
                sheet.merge_range(body_row + 1, 9, body_row + 1, 10, 'Taxes', format1)
                sheet.merge_range(body_row + 1, 9, body_row + 1, 10, 'Total', format1)

                sheet.write(body_row, 11, order.amount_untaxed, format3)
                sheet.write(body_row + 1, 11, order.amount_tax, format3)
                sheet.write(body_row + 1, 11, order.amount_total, format3)

            body_row = body_row + 3
            sheet.merge_range(body_row, 0, body_row, 10,
                              'Amount in words: %s' % order.amount_to_text(order.amount_total), footer_format)

            sheet.merge_range(body_row + 1, 0, body_row + 1, 10, order.notes, footer_format)

            body_row = body_row + 5

            sheet.merge_range(body_row, 0, body_row, 1, 'Prepared by', sig_format)
            sheet.merge_range(body_row, 3, body_row, 4, 'Checked by', sig_format)
            sheet.merge_range(body_row, 6, body_row, 7, 'Audit Department', sig_format)
            sheet.merge_range(body_row, 9, body_row, 10, 'Approved by', sig_format)


class InheritedPurchaseOrderLineCustomPOLc(models.Model):
    _inherit = 'purchase.order.line'
    _description = 'Purchase Order Line Inherit'
    _rec_name = 'product_id'

    other_cost = fields.Float(default=0, string='Other Cost', readonly=True, copy=False)
    other_cost_rate = fields.Float(default=0, copy=False)
    total_unit_price = fields.Float(default=0, compute='_compute_total_unit_price', string='Unit Per Cost', readonly=True, copy=False)
    net_total = fields.Float(default=0, compute='_compute_net_total', string='NetTotal', readonly=True)
    fixed_cost = fields.Float(default=0, copy=False)
    latest_other_cost = fields.Float(default=0, copy=False)
    # is_bonus_product = fields.Boolean(default=False, string="Bonus?")
    po_cost_particular_ids = fields.One2many('po.line.cost.particular', 'po_line_id', string='COST Line', copy=False)

    @api.depends('other_cost', 'other_cost_rate', 'price_unit')
    def _compute_total_unit_price(self):
        for rec in self:
            if rec.other_cost:
                other_cost = rec.other_cost / rec.product_qty
                rec.total_unit_price = other_cost + rec.price_unit
            else:
                rec.total_unit_price = rec.price_unit

    @api.depends('other_cost', 'price_subtotal')
    def _compute_net_total(self):
        for rec in self:
            total_price = rec.product_qty * rec.price_unit
            rec.net_total = (rec.other_cost + total_price + rec.tax_value)

    @api.constrains('product_id', 'is_bonus_product')
    def _check_unique_constraint_product(self):
        for rec in self:
            msg = 'Product and Same Bonus "%s"' % rec.product_id.name
            envobj = self.env['purchase.order.line']
            conditionlist = [('order_id', '=', rec.order_id.id), ('product_id', '=', rec.product_id.id),
                             ('is_bonus_product', '=', rec.is_bonus_product)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)


class InheritedPurchaseOrderCustomPOLcLine(models.Model):
    _name = "purchase.order.cost.line"
    _description = "Purchase Order Cost Line"
    _order = 'id asc'

    po_id = fields.Many2one('purchase.order', required=True, ondelete='cascade')
    purchase_type = fields.Selection('purchase.order', related='po_id.po_type')
    po_cost_particular_id = fields.Many2one('purchase.order.cost.particulars', required=True,
                                            domain="[('particular_type','in', [purchase_type, 'both'])]")
    is_calculate = fields.Boolean(default=True, related="po_cost_particular_id.is_calculate", string="Is Calculate?",
                                  readonly=True)
    is_other_cost_apply = fields.Boolean(default=False, string="Is Other Cost Apply?")
    vendor_id = fields.Many2one('res.partner', string="Vendor", domain="[('supplier_rank', '>', '0')]")
    name = fields.Char(related="po_cost_particular_id.name", string="Name", readonly=True)
    product_id = fields.Many2one('product.product', related="po_cost_particular_id.product_id")
    debit_acc_id = fields.Many2one('account.account', related="po_cost_particular_id.apply_cost_acc_id",
                                   string="Apply Cost Account", readonly=False)
    total_amount = fields.Float(string='Total Amount', required=True, default=0)
    actual_amount = fields.Float(default=0)
    note = fields.Char(string="Note")
    reference = fields.Char(string="Reference")
    product_ids = fields.Many2many('product.product')

    # @api.constrains('po_id', 'po_cost_particular_id')
    # def _check_unique_constraint_name(self):
    #     for rec in self:
    #         msg = 'PO Cost Particular  "%s"' % rec.po_cost_particular_id.name
    #         envobj = self.env['purchase.order.cost.line']
    #         conditionlist = [('po_id', '=', rec.po_id.id), ('po_cost_particular_id', '=', rec.po_cost_particular_id.id)]
    #         validator.check_duplicate_value(rec, envobj, conditionlist, msg)


# for saving distribution information in po line
class POLineCostParticular(models.Model):
    _name = "po.line.cost.particular"
    _description = "Purchase Order Cost Line"
    _order = 'po_cost_particular_id'

    po_line_id = fields.Many2one('purchase.order.line', required=True, ondelete='cascade')
    po_id = fields.Many2one('purchase.order', required=True, ondelete='cascade')
    po_cost_particular_id = fields.Many2one('purchase.order.cost.line', required=True, ondelete='cascade')
    total_amount = fields.Float(string='Amount', default=0)
    cost_amt = fields.Float(string='Cost', default=0)
