import logging

from odoo import models, fields, api, _
from odoo.exceptions import UserError, AccessError

_logger = logging.getLogger(__name__)


class StockMoveInherit(models.Model):
    _inherit = 'stock.move'
    _description = "Stock Move Inherit"

    challan_qty = fields.Float(string='Challan Qty.', default=0.0, copy=False, digits='Product Unit of Measure')
    expiry_date = fields.Date(string='Expiry Date')
    available_stock = fields.Float(string='On Hand Stock', compute='_compute_available_stock', digits='Product Unit of Measure')
    remarks = fields.Char(string="Remarks")

    @api.onchange('product_id')
    def _compute_available_stock(self):
        for rec in self:
            if rec.picking_id:
                if rec.picking_id.purchase_id:
                    if rec.product_id:
                        available_qty = rec.product_id.with_context({'location': rec.picking_id.location_dest_id.id}).qty_available
                        rec.available_stock = available_qty
                    else:
                        rec.available_stock = 0
                else:
                    if rec.product_id:
                        available_qty = rec.product_id.with_context({'location': rec.picking_id.location_id.id}).qty_available
                        rec.available_stock = available_qty
                    else:
                        rec.available_stock = 0

    def send_delivery_sms_to_customer(self, pickings):
        """Formats and sends delivery confirmation SMS for given pickings."""
        for picking in pickings:
            try:
                # Only send SMS for delivery orders
                if picking.picking_type_code != 'outgoing':
                    continue

                partner = picking.partner_id
                mobile = partner.mobile

                # Check partner preference
                if not partner.receive_delivery_sms:
                    picking.message_post(
                        body="No SMS was sent to the customer because the 'Receive Delivery SMS' field is set to False."
                    )
                    continue

                # Check mobile number
                if not mobile:
                    picking.message_post(
                        body="No SMS was sent as the customer does not have a mobile number."
                    )
                    continue

                # Prepare SMS text
                msg_text = (
                    "Delivery Order\n"
                    "Your Delivery Order has been confirmed. Delivery Number is {delivery}.\n"
                    "Sincerely,\n"
                    "{company} Store Dept.\n"
                ).format(
                    delivery=picking.name,
                    company=picking.company_id.name or self.env.company.name
                )

                # Send SMS via your SMS API
                response = self.env['sms.api'].sudo().custom_send_ssl_sms_api(mobile, msg_text)

                picking.message_post(
                    body=f"SMS sent to {mobile} for delivery {picking.name}."
                )

            except Exception as e:
                picking.message_post(
                    body=f"Failed to send SMS for delivery {picking.name}. Error: {str(e)}"
                )

    def _action_done(self, cancel_backorder=False):
        """Dilute other_cost on PO receipt (incoming at 0), then send delivery SMS."""
        # COST_GAP_INSTRUMENT begin
        for move in self:
            product = move.product_id
            if not product:
                continue
            picking = move.picking_id
            op = 'stock_move_done'
            if picking and picking.purchase_id and picking.picking_type_code == 'incoming':
                op = 'po_receipt'
            elif picking and picking.sale_id and picking.picking_type_code == 'outgoing':
                op = 'sale_delivery'
            elif picking and picking.picking_type_code == 'internal':
                op = 'internal_transfer'
            elif picking and picking.purchase_id:
                op = 'purchase_return_or_out'
            elif picking and picking.sale_id:
                op = 'sale_return_or_in'
            ref = picking.name if picking else (move.name or str(move.id))
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={cancel_backorder=%s, move_id=%s, qty_done=%s, product_qty=%s, '
                'price_unit=%s, state=%s} | out={}',
                'before', op, ref, product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                cancel_backorder, move.id, move.quantity_done, move.product_qty,
                move.price_unit, move.state,
            )
        # COST_GAP_INSTRUMENT end
        incoming_po = self.filtered(
            lambda m: m.picking_id
            and m.picking_id.purchase_id
            and m.picking_id.picking_type_code == 'incoming'
            and m.product_id
            and m.product_id.type != 'service'
        )
        before = {}
        for move in incoming_po:
            product = move.product_id
            if product.id not in before:
                before[product.id] = (
                    product.other_cost,
                    move.picking_id._internal_qty(product),
                )

        res = super(StockMoveInherit, self)._action_done(cancel_backorder)

        # Incoming qty contributes 0 other-cost until Apply Cost. Dilute the
        # product unit so inventory (standard_price + other_cost) * qty does
        # not keep the old rate on stock that has no landed cost yet.
        done_incoming = incoming_po.filtered(lambda m: m.state == 'done')
        seen = set()
        for move in done_incoming:
            product = move.product_id
            if product.id in seen:
                continue
            seen.add(product.id)
            old_oc, old_qty = before.get(product.id, (product.other_cost, 0.0))
            qty_in = sum(done_incoming.filtered(
                lambda m: m.product_id == product).mapped('product_qty'))
            if old_oc and qty_in > 0:
                new_oc = move.picking_id._weighted_avg_other_cost(
                    old_oc, old_qty, 0.0, qty_in)
                new_oc = float("{0:.3f}".format(new_oc))
                move.picking_id._set_product_other_cost(product, new_oc)
            for m in done_incoming.filtered(lambda x: x.product_id == product):
                m.other_cost = product.other_cost
            # COST_GAP_INSTRUMENT begin
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={old_oc=%s, old_qty=%s, qty_in=%s} | out={new_other=%s}',
                'after_oc_dilute', 'po_receipt',
                move.picking_id.name if move.picking_id else move.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                old_oc, old_qty, qty_in, product.other_cost,
            )
            # COST_GAP_INSTRUMENT end

        # COST_GAP_INSTRUMENT begin
        for move in self:
            product = move.product_id
            if not product:
                continue
            picking = move.picking_id
            op = 'stock_move_done'
            if picking and picking.purchase_id and picking.picking_type_code == 'incoming':
                op = 'po_receipt'
            elif picking and picking.sale_id and picking.picking_type_code == 'outgoing':
                op = 'sale_delivery'
            elif picking and picking.picking_type_code == 'internal':
                op = 'internal_transfer'
            ref = picking.name if picking else (move.name or str(move.id))
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={cancel_backorder=%s, move_id=%s, qty_done=%s, product_qty=%s, '
                'price_unit=%s} | out={state=%s, res_ids=%s}',
                'after', op, ref, product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                cancel_backorder, move.id, move.quantity_done, move.product_qty,
                move.price_unit, move.state, res.ids if res is not None else None,
            )
        # COST_GAP_INSTRUMENT end

        pickings = self.mapped('picking_id')
        if pickings:
            self.send_delivery_sms_to_customer(pickings)
        return res
    


class StockReturnPickingInheritCustomStock(models.TransientModel):
    _inherit = 'stock.return.picking'

    type = fields.Selection([
        ('0', 'Barcode Scan'),
        ('1', 'All Product')
    ], string='Type', copy=False, default='0')
    barcode_list = fields.Text(string="Barcode Scan")
    return_reason = fields.Text(string="Return Reason")

    @api.onchange('picking_id', 'type')
    def _onchange_picking_id(self):
        move_dest_exists = False
        product_return_moves = [(5,)]
        if self.picking_id and self.picking_id.state != 'done':
            raise UserError(_("You may only return Done pickings."))
        # In case we want to set specific default values (e.g. 'to_refund'), we must fetch the
        # default values for creation.
        line_fields = [f for f in self.env['stock.return.picking.line']._fields.keys()]
        product_return_moves_data_tmpl = self.env['stock.return.picking.line'].default_get(line_fields)
        for move in self.picking_id.move_lines:
            if move.state == 'cancel':
                continue
            if move.scrapped:
                continue
            if move.move_dest_ids:
                move_dest_exists = True
            product_return_moves_data = dict(product_return_moves_data_tmpl)
            product_return_moves_data.update(self._prepare_stock_return_picking_line_vals_from_move(move))
            product_return_moves.append((0, 0, product_return_moves_data))
        if self.picking_id and not product_return_moves:
            raise UserError(
                _("No products to return (only lines in Done state and not fully returned yet can be returned)."))
        if self.picking_id:
            if self.type == '1':
                self.product_return_moves = product_return_moves
            else:
                self.product_return_moves = None
            self.move_dest_exists = move_dest_exists
            self.parent_location_id = self.picking_id.picking_type_id.warehouse_id and self.picking_id.picking_type_id.warehouse_id.view_location_id.id or self.picking_id.location_id.location_id.id
            self.original_location_id = self.picking_id.location_id.id
            location_id = self.picking_id.location_id.id
            if self.picking_id.picking_type_id.return_picking_type_id.default_location_dest_id.return_location:
                location_id = self.picking_id.picking_type_id.return_picking_type_id.default_location_dest_id.id
            self.location_id = location_id

    def barcode_scan(self):
        if self.barcode_list:
            self.product_return_moves = None
            pro_ids = [line.product_id.id for line in self.picking_id.move_ids_without_package]
            pro_lines = []
            barcode_list = self.barcode_list.split('\n')
            for rec in barcode_list:
                product_obj = self.env['product.product'].search([('product_code', '=', rec)], limit=1)
                if product_obj.id not in pro_ids:
                    product_obj = self.env['product.product'].search([('barcode', '=', rec)], limit=1)
                    if product_obj.id not in pro_ids:
                        raise UserError(
                            _("%s This Barcode does not exist in this Transfer.")%(rec))

                if product_obj:
                    move_id = self.env['stock.move'].search([('product_id', '=', product_obj.id), ('picking_id', '=', self.picking_id.id)])
                    pro_dict = {
                        'product_id': product_obj.id,
                        'quantity': move_id.product_uom_qty,
                        'uom_id': product_obj.uom_id.id,
                        'move_id': move_id.id,
                    }
                    pro_lines.append((0, 0, pro_dict))
            self.product_return_moves = pro_lines

            return {
                'name': _('Reverse Transfer'),
                'context': self.env.context,
                'view_type': 'form',
                'view_mode': 'form',
                'res_model': 'stock.return.picking',
                'res_id': self.id,
                'view_id': False,
                'type': 'ir.actions.act_window',
                'target': 'new',
            }

    def create_returns(self):
        GROUP_MAPPING = {
            'outgoing': 'custom_common_settings.group_can_sales_return',
            'incoming': 'custom_common_settings.group_can_purchase_return',
            'internal': 'custom_common_settings.group_can_internal_transfer_return'
        }

        picking_type_code = self.picking_id.picking_type_id.code

        required_group = GROUP_MAPPING.get(picking_type_code)

        if required_group and not self.env.user.has_group(required_group):
            raise AccessError("You do not have the required permissions to create a return for this picking type.")

        res = super(StockReturnPickingInheritCustomStock, self).create_returns()
        if res:
            picking_obj = self.env['stock.picking']
            return_pickings = picking_obj.browse([res['res_id']])
            return_pickings.return_reason = self.return_reason

            return res
