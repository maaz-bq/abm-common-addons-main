import logging

from odoo import models, _, fields, api
from datetime import date
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


# Auto bill and invoice creation when validate products
class StockPickingInheritCustomStock(models.Model):
    _inherit = 'stock.picking'
    _description = "Stock Picking Inherit"

    return_reason = fields.Text(string="Return/Cancel Reason")
    sequence_code = fields.Char(related='picking_type_id.sequence_code', store=True)

    def _compute_courier_count(self):
        all_courier = self.env['courier.service'].search([('picking_id', '=', self.id)])
        total_count = len(all_courier)
        self.sudo().courier_count = total_count
        if self.sale_id:
            self.sudo().is_show_courier = True

    courier_count = fields.Integer(default=0, compute='_compute_courier_count', string='Courier Count')
    is_show_courier = fields.Boolean(default=False)
    challan_no = fields.Char(string="Challan No.")
    challan_date = fields.Date(string="Challan Date")
    courier_ids = fields.One2many('courier.service', 'picking_id', string='Courier Line', copy=False)
    terms_condition_id = fields.Many2one('stock.terms.condition', string='Terms & Condition Title', default=lambda self: self.__def_terms_condition())
    terms_condtion_details = fields.Html('Terms Condition Details')
    is_transfer_release = fields.Boolean(string='Is Transfer Release?', default=False, copy=False)
    is_validate_button_show = fields.Boolean(default=False, copy=False)

    def action_confirm(self):
        res = super(StockPickingInheritCustomStock, self).action_confirm()
        if self.sequence_code == 'INT':
            self.show_validate = False
        return res

    @api.depends('state', 'is_locked')
    def _compute_show_validate(self):
        for picking in self:
            if not (picking.immediate_transfer) and picking.state == 'draft':
                picking.show_validate = False
            elif picking.state not in ('draft', 'waiting', 'confirmed', 'assigned') or not picking.is_locked:
                picking.show_validate = False
            else:
                if self.sequence_code == 'INT':
                    if not self.is_transfer_release:
                        self.show_validate = False
                    elif self.env.context.get('is_validate_button_show') == None:
                        picking.show_validate = False
                    else:
                        picking.show_validate = True
                else:
                    picking.show_validate = True

    def action_transfer_release(self):
        self.is_transfer_release = True
        self.show_validate = True

    @api.model
    def __def_terms_condition(self):
        terms_cond = self.env['stock.terms.condition'].search([('id', '!=', False)], order="id asc", limit=1)
        return terms_cond.id

    @api.onchange('terms_condition_id')
    def onchange_terms_condition_id(self):
        if self.terms_condition_id:
            # disc = {
            #     '$total_amount': '<b>' + str(math.floor(self.amount_total_tmp)) + '0</b>',
            #     '$delivery_date': '<b>' + str(self.date_order) + '</b>',
            #     '$supplier_name': '<b>' + str(self.partner_id.name) + '</b>',
            # }
            # final_temrs = re.sub('<[^>]+>', '', self.terms_condition_id.description)
            self.terms_condtion_details = self.terms_condition_id.description
            # '\n' +  'Total Amount: ' ' <b>' + str(math.floor(self.amount_total_tmp)) + '0</b>' '\n' + 'Delivery Date: ' ' <b>' + str(self.date_order) + '</b>' + '\n' +  'Supplier Name: ' ' <b>' + str(self.partner_id.name) + '</b>'
        else:
            self.terms_condtion_details = ''

    def action_account_move_journal(self):
        account_move_obj = self.env['account.move'].search([('picking_id', '=', self.id), ('type', '=', 'entry')])
        if not account_move_obj:
            raise UserError(_('No Journal Entry Found.'))
        action_vals = {
            'name': _('Journal'),
            'domain': [('id', 'in', account_move_obj.ids)],
            'res_model': 'account.move',
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'context': {
                'default_type': 'entry',
            }
        }
        return action_vals

    def copy(self, default=None):
        res = super(StockPickingInheritCustomStock, self).copy(default)
        if self.purchase_id:
            res.purchase_id = False
            res.group_id = False
            res.origin = ''
            for rec in res.move_ids_without_package:
                rec.purchase_line_id = False
            res.action_confirm()
        return res

    def _internal_qty(self, product):
        """On-hand in internal locations only."""
        if not product:
            return 0.0
        self.env.cr.execute("""
            SELECT COALESCE(SUM(sq.quantity), 0)
            FROM stock_quant sq
            INNER JOIN stock_location sl ON sl.id = sq.location_id
            WHERE sq.product_id = %s
              AND sq.quantity > 0
              AND sl.usage = 'internal'
        """, (product.id,))
        return self.env.cr.fetchone()[0] or 0.0

    def _set_product_other_cost(self, product, new_rate):
        """Write product.other_cost once, then all positive internal quants in ONE write()."""
        product.other_cost = new_rate
        quants = self.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        if quants:
            quants.sudo().write({'other_cost_rate': new_rate})

    def _weighted_avg_other_cost(self, old_rate, old_qty, added_total, added_qty):
        denom = old_qty + added_qty
        if denom <= 0:
            return old_rate
        return ((old_rate * old_qty) + added_total) / denom

    def _average_other_cost(self, current_other_cost, current_qty, incoming_other_cost, incoming_qty):
        """Compatible wrapper for MO. PO receipts dilute in stock.move._action_done (incoming=0);
        Apply Cost adds latest_other_cost onto the quant pool."""
        added_total = incoming_other_cost
        if self.purchase_id:
            # Landed cost is applied later; receipt averaging always uses 0 here.
            added_total = 0.0
        return self._weighted_avg_other_cost(
            current_other_cost, current_qty, added_total, incoming_qty)

    def button_validate(self):
        # COST_GAP_INSTRUMENT begin
        for picking in self:
            for move in picking.move_lines:
                product = move.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={picking_state=%s, picking_type=%s, qty_done=%s, '
                    'purchase_id=%s, sale_id=%s} | out={}',
                    'before', 'picking_validate', picking.name,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    picking.state, picking.picking_type_code, move.quantity_done,
                    picking.purchase_id.name if picking.purchase_id else None,
                    picking.sale_id.name if picking.sale_id else None,
                )
        # COST_GAP_INSTRUMENT end
        res = super(StockPickingInheritCustomStock, self).button_validate()
        # COST_GAP_INSTRUMENT begin
        for picking in self:
            for move in picking.move_lines:
                product = move.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={picking_type=%s, qty_done=%s} | '
                    'out={picking_state=%s, move_state=%s, res=%s}',
                    'after', 'picking_validate', picking.name,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    picking.picking_type_code, move.quantity_done,
                    picking.state, move.state, res,
                )
        # COST_GAP_INSTRUMENT end
        # update location id in move line
        if self.location_dest_id.usage == 'inventory':
            move_id = self.env['account.move'].search([('picking_id', '=', self.id)], limit=1)
            for rec in move_id.line_ids:
                if rec.credit > 0:
                    rec.location_id = self.location_id.id
                else:
                    rec.location_id = self.location_dest_id.id

        # Incoming PO: other_cost is diluted in stock.move._action_done; do not
        # overwrite price_unit (AVCO). Sale / internal still copy product costs.
        is_incoming_po = bool(self.purchase_id and self.picking_type_code == 'incoming')
        if not is_incoming_po:
            for move_line in self.move_lines:
                move_line.price_unit = move_line.product_id.standard_price
                move_line.other_cost = move_line.product_id.other_cost

        if self.purchase_id:
            if res == None:
                self.create_bill()
        elif self.sale_id:
            if res == None:
                self.create_invoice()

                # sending sms to customer
                # self.send_delivery_sms_to_customer()
        else:
            # Backdate Transfer validate
            key_val = self.env['custom.common.settings'].search([('key', '=', 'transfer_backdate_allowed')], limit=1)
            if key_val.value:
                if self.scheduled_date:
                    for rec in self.move_lines:
                        scheduled_date = self.scheduled_date
                        rec.date = scheduled_date
                        for m in rec.move_line_ids:
                            m.date = scheduled_date
                        raw_move_obj = self.env['account.move'].search([('picking_id', '=', self.id)])
                        raw_move_obj.date = scheduled_date
        return res

    # creating invoice
    def create_invoice(self, backorder=None):
        # checking if project.project is installed and project_id in sale_order
        cus_project_obj = self.env['ir.module.module'].sudo().search([('name', '=', 'custom_project'), ('state', '=', 'installed')], limit=1)
        project_obj = self.env['ir.model'].sudo().search([('model', '=', 'project.project')], limit=1)
        project_id_field_obj = self.env['ir.model.fields'].sudo().search([('model', '=', 'account.move'), ('name', '=', 'project_id')], limit=1)

        # previous date change in stock move by sale date
        date_order = self._context.get('force_period_date', fields.Date.context_today(self))
        key_val = self.env['custom.common.settings'].search([('key', '=', 'sale_backdate_allowed')], limit=1)
        if key_val.value:
            for rec in self.move_lines:
                date_order = self.sale_id.date_order
                rec.date = date_order
                for m in rec.move_line_ids:
                    m.date = date_order

        # if sale return
        if self.picking_type_id.code == 'incoming':
            type = 'out_refund'
        else:
            type = 'out_invoice'
        if self.sale_id:
            order_id = self.sale_id.id
        else:
            order_id = None
        inv_list = []
        for rec in self.sale_id.invoice_ids:
            inv_list.append(rec.id)
        invoice_line = []
        for data in self.move_lines:
            qty_delivered = float("{0:.2f}".format(data.sale_line_id.qty_delivered))
            if qty_delivered > data.sale_line_id.product_uom_qty:
                raise UserError(_('Done Qty can not be greater than Reserved Quantity.'))
            if data.quantity_done != 0:
                moveLineData = {
                    'name': data.product_id.name,
                    'parent_state': 'draft',
                    'sale_line_ids': [(6, 0, [data.sale_line_id.id])],
                    'partner_id': self.partner_id,
                    'customer_reference_id': self.sale_id.customer_reference_id,
                    'product_id': data.product_id.id,
                    'product_uom_id': data.product_id.uom_id.id,
                    'quantity': data.quantity_done,
                    'price_unit': data.sale_line_id.price_unit,
                    'discount': data.sale_line_id.discount,
                    'is_rounding_line': False,
                    'exclude_from_invoice_tab': False,
                    'is_landed_costs_line': False,
                }
                invoice_line.append((0, 0, moveLineData))
        if self.sale_id:
            if self.sale_id.is_service_invoice == False:
                for data in self.sale_id.order_line:
                    if data.product_id.type == 'service':
                        moveLineDataService = {
                            'name': data.product_id.name,
                            'parent_state': 'draft',
                            'sale_line_ids': [(6, 0, [data.id])],
                            'partner_id': self.partner_id,
                            'customer_reference_id': self.sale_id.customer_reference_id,
                            'product_id': data.product_id.id,
                            'product_uom_id': data.product_id.uom_id.id,
                            'quantity': data.product_uom_qty,
                            'price_unit': data.price_unit,
                            'discount': data.discount,
                            'is_rounding_line': False,
                            'exclude_from_invoice_tab': False,
                            'is_landed_costs_line': False,
                        }
                        invoice_line.append((0, 0, moveLineDataService))
                self.sale_id.is_service_invoice = True

        move_vals = {
            'state': 'draft',
            'order_id': order_id,
            'courier_service_id': self.sale_id.courier_id,
            'customer_reference_id': self.sale_id.customer_reference_id,
            'courier_payment_type': self.sale_id.courier_payment_type,
            'picking_id': self.id,
            'credit_tenor_date': self.sale_id.credit_tenor_date,
            'invoice_origin': self.name,
            'partner_id': self.partner_id,
            'invoice_date_due': date.today(),
            'type': type,
            'date': date_order,
            'location_id': self.sale_id.shop_id,
            'base_id': self.sale_id.base_id.id or None,
            'name': '/',
            'invoice_line_ids': invoice_line,
            'team_id': self.sale_id.team_id.id or None,
            'invoice_user_id': self.sale_id.user_id.id,
        }
        if cus_project_obj:
            move_vals['project_id'] = self.sale_id.project_id.id or None

        inv_data = self.env['account.move'].create(move_vals)
        inv_list.append(inv_data['id'])
        for rec in inv_data.line_ids:
            if self.sale_id.shop_id:
                rec.location_id = self.sale_id.shop_id
        auto_invoice_rows = self.env['custom.common.settings'].search([('key', '=', 'auto_invoice_post')], limit=1)
        if auto_invoice_rows.value == True:
            inv_data.post()
        self.sale_id.invoice_ids = [(6, 0, inv_list)]
        self.sale_id.invoice_status = 'invoiced'
        self.sale_id.invoice_count = len(inv_list)

        # ----------------
        if backorder != 'no_backorder':
            for rec in self.move_lines:
                if self.picking_type_id.code != 'incoming':
                    reserve_stock = rec.sale_line_id.order_reserve_stock
                    rec.sale_line_id.order_reserve_stock = reserve_stock - rec.quantity_done
        else:
            for rec in self.move_lines:
                if self.picking_type_id.code != 'incoming':
                    rec.sale_line_id.order_reserve_stock = 0

        return True

    # creating bill
    def create_bill(self):
        # previous date change in stock move by po date
        date_order = self._context.get('force_period_date', fields.Date.context_today(self))
        key_val = self.env['custom.common.settings'].search([('key', '=', 'po_backdate_allowed')], limit=1)
        if key_val.value:
            for rec in self.move_lines:
                date_order = self.purchase_id.date_order
                rec.date = date_order
                for m in rec.move_line_ids:
                    m.date = date_order
        type = ''
        # if purchase return
        if self.picking_type_id.code == 'outgoing':
            type = 'in_refund'
        else:
            type = 'in_invoice'
        inv_list = []
        for rec in self.purchase_id.invoice_ids:
            inv_list.append(rec.id)
        invoice_line = []
        for data in self.move_lines:
            if data.quantity_done != 0:
                moveLineData = {
                    'name': data.product_id.name,
                    'parent_state': 'draft',
                    'purchase_line_id': data.purchase_line_id,
                    'partner_id': self.partner_id,
                    'product_id': data.product_id.id,
                    'product_uom_id': data.product_id.uom_id.id,
                    'quantity': data.quantity_done,
                    'discount_amount': data.purchase_line_id.fixed_discount,
                    'discount': data.purchase_line_id.discount,
                    'price_unit': data.purchase_line_id.price_unit,
                    'is_rounding_line': False,
                    'exclude_from_invoice_tab': False,
                    'is_landed_costs_line': False,
                    'is_bonus_product': data.purchase_line_id.is_bonus_product,
                }
                invoice_line.append((0, 0, moveLineData))
                
        if self.purchase_id.is_service_invoice == False:
            for data in self.purchase_id.order_line:
                if data.product_id.type == 'service':
                    if not data.product_id.property_account_income_id:
                        raise UserError(_('You Have To Add Account For This Product \'%s\'.') % (data.product_id.name))
                    moveLineDataService = {
                        'account_id': data.product_id.property_account_income_id.id,
                        'name': data.product_id.name,
                        'parent_state': 'draft',
                        'purchase_line_id': data.id,
                        'partner_id': self.partner_id,
                        'product_id': data.product_id.id,
                        'product_uom_id': data.product_id.uom_id.id,
                        'quantity': data.product_uom_qty,
                        'price_unit': data.price_unit,
                        'is_rounding_line': False,
                        'exclude_from_invoice_tab': False,
                        'is_landed_costs_line': False,
                        'is_bonus_product': data.is_bonus_product,
                    }
                    invoice_line.append((0, 0, moveLineDataService))
            self.purchase_id.is_service_invoice = True
        inv_data = self.env['account.move'].create({
            'state': 'draft',
            'po_id': self.purchase_id.id,
            'currency_id': self.purchase_id.currency_id.id,
            'challan_no': self.challan_no,
            'lc_no': self.purchase_id.lc_no,
            'po_lc_id': self.purchase_id.po_lc_id.id,
            'ref': self.purchase_id.ref_no,
            'invoice_origin': self.name,
            'credit_tenor_date': self.purchase_id.credit_tenor_date,
            'partner_id': self.partner_id,
            'invoice_date_due': date.today(),
            'type': type,
            'date': date_order,
            'name': '/',
            'invoice_line_ids': invoice_line
        })
        # for x, y in zip(inv_data.invoice_line_ids, self.purchase_id.order_line):
        #     x.discount_amount = y.fixed_discount
        #     x._onchange_discount_amount_line()

        inv_list.append(inv_data['id'])
        auto_bill_rows = self.env['custom.common.settings'].search([('key', '=', 'auto_bill_post')], limit=1)
        if auto_bill_rows.value:
            inv_data.post()
        self.purchase_id.invoice_ids = [(6, 0, inv_list)]
        self.purchase_id.invoice_count = len(inv_list)

        return True

    def action_cancel(self):
        if self:
            res = super(StockPickingInheritCustomStock, self).action_cancel()
            for record in self:
                if not record.note:
                    raise UserError(_('Note is Mandatory while Canceling.'))
                if record.sale_id:
                    for rec in record.move_lines:
                        rec.sale_line_id.order_reserve_stock = 0
            return res

    def send_sms_notification(self):
        template_obj = self.env['sms.template.custom'].search([('type', '=', 'delivery'), ('is_active', '=', True)],
                                                              limit=1)
        if template_obj:
            courier_rows = self.env['courier.service'].search([('picking_id', '=', self.id)])
            courier_str = ''
            courier_str = ", ".join([x.vendor_id.name for x in courier_rows])

            sms_obj = self.env['sms.outbox.details']

            sms_text = template_obj.sms_format
            cus_name = self.partner_id.name
            final_sms = sms_text.replace('$order_no', str(self.sale_id.name)).replace('$delivery_no',
                                                                                      str(self.name)).replace(
                '$courier_ref', courier_str)
            mobile = ''
            if self.partner_id.mobile:
                mobile = self.partner_id.mobile
            else:
                raise UserError(_('Required Customer Mobile No.'))

            sms_data = {'module_name': '4',
                        'source_ref': 'Delivery:' + self.name,
                        'mobile_no': self.partner_id.mobile,
                        'msg_body': final_sms,
                        'is_header_sent': template_obj.is_header_sent,
                        'is_footer_sent': template_obj.is_footer_sent,
                        'header_text': template_obj.header_text,
                        'footer_text': template_obj.footer_text
                        }
            sms_obj.sudo().create(sms_data)
        return True


# stock immediate transfer (create auto invoice and bill)
class StockImmediateTransferInherit(models.TransientModel):
    _inherit = 'stock.immediate.transfer'

    def process(self):
        res = super(StockImmediateTransferInherit, self).process()
        if res == False:
            # update location id in move line
            if self.pick_ids.location_dest_id.usage == 'inventory':
                move_id = self.env['account.move'].search([('picking_id', '=', self.pick_ids.id)], limit=1)
                for rec in move_id.line_ids:
                    if rec.credit > 0:
                        rec.location_id = self.pick_ids.location_id.id
                    else:
                        rec.location_id = self.pick_ids.location_dest_id.id

            for rec in self.pick_ids:
                if rec.purchase_id:
                    StockPickingInheritCustomStock.create_bill(self.pick_ids)
                elif rec.sale_id:
                    StockPickingInheritCustomStock.create_invoice(self.pick_ids)
        return res


# partially done quantity -- Create Backorder button (create auto invoice and bill)
class StockBackorderConfirmationInherit(models.TransientModel):
    _inherit = 'stock.backorder.confirmation'

    # backorder
    def process(self):
        self._process()
        # update location id in move line
        if self.pick_ids.location_dest_id.usage == 'inventory':
            move_id = self.env['account.move'].search([('picking_id', '=', self.pick_ids.id)], limit=1)
            for rec in move_id.line_ids:
                if rec.credit > 0:
                    rec.location_id = self.pick_ids.location_id.id
                else:
                    rec.location_id = self.pick_ids.location_dest_id.id

        for rec in self.pick_ids:
            if rec.purchase_id:
                StockPickingInheritCustomStock.create_bill(self.pick_ids)
            elif rec.sale_id:
                StockPickingInheritCustomStock.create_invoice(self.pick_ids)

    # no backorder
    def process_cancel_backorder(self):
        self._process(cancel_backorder=True)
        # update location id in move line
        if self.pick_ids.location_dest_id.usage == 'inventory':
            move_id = self.env['account.move'].search([('picking_id', '=', self.pick_ids.id)], limit=1)
            for rec in move_id.line_ids:
                if rec.credit > 0:
                    rec.location_id = self.pick_ids.location_id.id
                else:
                    rec.location_id = self.pick_ids.location_dest_id.id

        for rec in self.pick_ids:
            if rec.purchase_id:
                StockPickingInheritCustomStock.create_bill(self.pick_ids)
            elif rec.sale_id:
                StockPickingInheritCustomStock.create_invoice(self.pick_ids, 'no_backorder')


# product return from warehouse to vendor -- Return button (create auto invoice and bill)
# class ReturnPickingInherit(models.TransientModel):
#     _inherit = 'stock.return.picking'
#
#     def create_returns(self):
#         res = super(ReturnPickingInherit, self)._create_returns()
#         pickings = self.env['stock.picking'].browse(res[0])
#         if pickings:
#             print(pickings.purchase_id)
#             if pickings.purchase_id:
#                 StockPickingInheritCustomPoLc.create_bill(pickings)
#             elif pickings.sale_id:
#                 StockPickingInheritCustomPoLc.create_invoice(self.picking_id)
#         return res

class STJournalPrintReport(models.AbstractModel):
    _name = 'report.custom_stock.stock_journal_template_id'
    _description = 'Employee Settlement Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        account_move_obj = self.env['account.move'].search([('picking_id', '=', docids[0]), ('type', '=', 'entry')],
                                                           limit=1)
        if not account_move_obj:
            raise UserError(_('No Journal Entry Found.'))
        return {
            'doc_ids': docids,
            'doc_model': 'stock.picking',
            'docs': account_move_obj,
            'data': data,
        }

