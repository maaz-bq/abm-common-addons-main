import logging

from odoo import models, fields, _, api
from odoo.exceptions import UserError
from odoo.addons.helper import validator

_logger = logging.getLogger(__name__)


class CostDistribution(models.TransientModel):
    _name = 'po.cost.distribution.wizard'
    _description = 'Purchase Order Cost Distribution'
    
    po_id = fields.Many2one('purchase.order', required=True, ondelete='cascade')
    name = fields.Char(string='Name', readonly=True)
    po_cost_ref_ids = fields.One2many('po.cost.distribution.particular.wizard', 'head_id',
                                      string='Other COST Line')
    po_ref_ids = fields.One2many('po.cost.distribution.line.wizard', 'head_id', string='COST Line')
    total_amount = fields.Float(string='Amount', default=0)
    is_editable = fields.Boolean(string="Is Editable?", default=False)

    @api.model
    def default_get(self, fields):
        res = super(CostDistribution, self).default_get(fields)
        product_list = []

        other_cost_list = []
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)
        total_cost_amount = 0

        if po_obj:
            for ord_line in po_obj.po_cost_line_ids:
                pro_ids = []
                for rec in ord_line.product_ids:
                    pro_ids.append(rec.id)
                total_amount = ord_line.total_amount
                if ord_line.actual_amount:
                    actual_amount = ord_line.actual_amount
                else:
                    actual_amount = ord_line.total_amount
                    ord_line.actual_amount = ord_line.total_amount
                is_calculate = ord_line.is_calculate
                is_other_cost_apply = ord_line.is_other_cost_apply
                if ord_line.is_calculate == True:
                    total_cost_amount += total_amount
                other_cost_list.append((0, 0, {'po_id':po_id,'po_cost_line_id': ord_line.id,
                                               'total_amount': total_amount,'actual_amount': actual_amount,'is_calculate': is_calculate,
                                               'is_other_cost_apply': is_other_cost_apply,'product_ids': [(6, 0, pro_ids)]}))

            if 'po_cost_ref_ids' in fields:
                res.update({'po_cost_ref_ids': other_cost_list})

            for line in po_obj.order_line:
                other_cost = line.other_cost
                # latest_other_cost = line.latest_other_cost
                product_qty = line.product_qty
                qty_received = line.qty_received
                fixed_cost = line.fixed_cost
                total_price = line.subtotal_with_tax
                cost_details_list = []
                for rec in line.po_cost_particular_ids:
                    cost_details_list.append((0, 0, {'po_cost_line_id': rec.po_cost_particular_id.id, 'cost_amt': rec.cost_amt, 'total_amount': rec.total_amount}))
                if line.product_id.type != 'service':
                    product_list.append(
                        (0, 0, {'po_id':po_id,'po_line_id': line.id, 'other_cost': other_cost,'quantity': product_qty, 'qty_received': qty_received,
                                'fixed_cost': fixed_cost, 'line_detail_ids': cost_details_list,'is_editable': False,'total_price': total_price}))

            if 'po_ref_ids' in fields:
                res.update({'po_id': po_obj.id,'is_editable': False,'name': po_obj.name, 'total_amount': total_cost_amount, 'po_ref_ids': product_list})
        return res

    def distribute_cost_by_amount_demand_receive_qty(self):
        # COST_GAP_INSTRUMENT begin
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)
        for line in po_obj.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, latest_other_cost=%s, qty_received=%s, line_other_cost=%s, fixed_cost=%s} | out={std=%s, other=%s}',
                'before', 'cost_distribution_demand_receive', po_obj.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, line.latest_other_cost, line.qty_received, line.other_cost, line.fixed_cost,
                product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end
        if len(self.po_cost_ref_ids) < 1:
            raise UserError(_("Warning! No PO Cost line!."))
        total_amount = 0
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)
        button_name = self.env.context.get('button_name')

        # clear other costs field before distribute
        total_fixed_cost = 0
        for po_line in self.po_ref_ids:
            total_fixed_cost += po_line.fixed_cost
            po_line.other_cost = 0
            po_line.latest_other_cost = 0

        # checking particulars and distribute costs === is_other_cost_apply == false
        for data in self.po_cost_ref_ids:
            # for specific particulars who have products and not cost applied ============ product_ids
            if data.po_cost_line_id.is_calculate and data.product_ids and not data.po_cost_line_id.is_other_cost_apply:
                # sum specific product qty
                not_applied_total_specific_product_qty = 0
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.fixed_cost < 1:
                            if po_line.po_line_id.product_id.id == pro.id:
                                if button_name == 'demand_qty':
                                    not_applied_total_specific_product_qty += po_line.quantity
                                elif button_name == 'receive_qty':
                                    not_applied_total_specific_product_qty += po_line.qty_received
                                else:
                                    not_applied_total_specific_product_qty += po_line.total_price
                # cost distribution to specific products ============
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.fixed_cost < 1:
                            if po_line.po_line_id.product_id.id == pro.id:
                                if not_applied_total_specific_product_qty:
                                    not_applied_avg_amount = data.actual_amount / not_applied_total_specific_product_qty
                                    if button_name == 'demand_qty':
                                        not_applied_qty = po_line.quantity
                                    elif button_name == 'receive_qty':
                                        not_applied_qty = po_line.qty_received
                                    else:
                                        not_applied_qty = po_line.total_price
                                    not_applied_other_cost = not_applied_qty * not_applied_avg_amount
                                    if po_line.latest_other_cost:
                                        po_line.latest_other_cost += not_applied_other_cost
                                    else:
                                        po_line.latest_other_cost = not_applied_other_cost
                        else:
                            po_line.latest_other_cost = po_line.fixed_cost

            # for all particulars who don't have any products and not cost applied =============.no product_ids
            elif data.po_cost_line_id.is_calculate and not data.po_cost_line_id.is_other_cost_apply and not data.product_ids:
                # sum all product qty
                not_applied_total_without_specific_product_qty = 0
                for po_line in self.po_ref_ids:
                    if po_line.fixed_cost < 1:
                        if button_name == 'demand_qty':
                            not_applied_total_without_specific_product_qty += po_line.quantity
                        elif button_name == 'receive_qty':
                            not_applied_total_without_specific_product_qty += po_line.qty_received
                        else:
                            not_applied_total_without_specific_product_qty += po_line.total_price
                # cost distribution to all products
                for po_line in self.po_ref_ids:
                    if po_line.fixed_cost < 1:
                        if not_applied_total_without_specific_product_qty:
                            not_applied_avg_amount = data.actual_amount / not_applied_total_without_specific_product_qty
                            if button_name == 'demand_qty':
                                not_applied_qty = po_line.quantity
                            elif button_name == 'receive_qty':
                                not_applied_qty = po_line.qty_received
                            else:
                                not_applied_qty = po_line.total_price
                            not_applied_other_cost = not_applied_qty * not_applied_avg_amount
                            if po_line.latest_other_cost:
                                po_line.latest_other_cost += not_applied_other_cost
                            else:
                                po_line.latest_other_cost = not_applied_other_cost
                    else:
                        po_line.latest_other_cost = po_line.fixed_cost

        # checking particulars and distribute costs === is_other_cost_apply == all
        for data in self.po_cost_ref_ids:
            # for all specific particulars who have products ============
            if data.po_cost_line_id.is_calculate and data.product_ids:
                # sum specific product qty
                total_specific_product_qty = 0
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.fixed_cost < 1:
                            if po_line.po_line_id.product_id.id == pro.id:
                                if button_name == 'demand_qty':
                                    total_specific_product_qty += po_line.quantity
                                elif button_name == 'receive_qty':
                                    total_specific_product_qty += po_line.qty_received
                                else:
                                    total_specific_product_qty += po_line.total_price
                # cost distribution to specific products
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.fixed_cost < 1:
                            if po_line.po_line_id.product_id.id == pro.id:
                                if total_specific_product_qty:
                                    avg_amount = data.actual_amount / total_specific_product_qty
                                    if button_name == 'demand_qty':
                                        applied_qty = po_line.quantity
                                    elif button_name == 'receive_qty':
                                        applied_qty = po_line.qty_received
                                    else:
                                        applied_qty = po_line.total_price
                                    other_cost = applied_qty * avg_amount
                                    if po_line.other_cost:
                                        po_line.other_cost += other_cost
                                    else:
                                        po_line.other_cost = other_cost
                        else:
                            po_line.other_cost = po_line.fixed_cost

            # for all particulars who don't have any products. =================
            elif data.po_cost_line_id.is_calculate and not data.product_ids:
                # sum all product qty
                total_without_specific_product_qty = 0
                for po_line in self.po_ref_ids:
                    if po_line.fixed_cost < 1:
                        if button_name == 'demand_qty':
                            total_without_specific_product_qty += po_line.quantity
                        elif button_name == 'receive_qty':
                            total_without_specific_product_qty += po_line.qty_received
                        else:
                            total_without_specific_product_qty += po_line.total_price
                # cost distribution to all products =============
                for po_line in self.po_ref_ids:
                    if po_line.fixed_cost < 1:
                        if total_without_specific_product_qty:
                            avg_amount = data.actual_amount / total_without_specific_product_qty
                            if button_name == 'demand_qty':
                                applied_qty = po_line.quantity
                            elif button_name == 'receive_qty':
                                applied_qty = po_line.qty_received
                            else:
                                applied_qty = po_line.total_price
                            other_cost = applied_qty * avg_amount
                            if po_line.other_cost:
                                po_line.other_cost += other_cost
                            else:
                                po_line.other_cost = other_cost
                    else:
                        po_line.other_cost = po_line.fixed_cost

            # reset is_calculate and is_other_cost_apply in head
            if data.po_cost_line_id.is_calculate:
                amount = data.po_cost_line_id.total_amount
                total_amount += amount
                data.update({'is_calculate': True})
            if data.po_cost_line_id.is_other_cost_apply:
                data.update({'is_other_cost_apply': True})

        self.write({'total_amount': total_amount,'name': po_obj.name})

        # COST_GAP_INSTRUMENT begin
        for line in po_obj.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, latest_other_cost=%s, qty_received=%s, line_other_cost=%s, fixed_cost=%s} | out={std=%s, other=%s}',
                'after', 'cost_distribution_demand_receive', po_obj.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, line.latest_other_cost, line.qty_received, line.other_cost, line.fixed_cost,
                product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end

        return {
            'name': _('PO Cost Distribution'),
            'context': self.env.context,
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'po.cost.distribution.wizard',
            'res_id': self.id,
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }

    def distribute_by_amount(self):
        # COST_GAP_INSTRUMENT begin
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)
        for line in po_obj.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, latest_other_cost=%s, qty_received=%s, line_other_cost=%s, fixed_cost=%s} | out={std=%s, other=%s}',
                'before', 'cost_distribution_by_amount', po_obj.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, line.latest_other_cost, line.qty_received, line.other_cost, line.fixed_cost,
                product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end
        if len(self.po_cost_ref_ids) < 1:
            raise UserError(_("Warning! No PO Cost line!."))
        total_amount = 0
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)

        # clear other costs field before distribute
        for po_line in self.po_ref_ids:
            po_line.other_cost = 0
            po_line.latest_other_cost = 0

        # checking particulars and distribute costs === is_other_cost_apply == false
        for data in self.po_cost_ref_ids:
            # for specific particulars who have products and not cost applied ============ product_ids
            if data.po_cost_line_id.is_calculate and data.product_ids and not data.po_cost_line_id.is_other_cost_apply:
                # sum specific product qty
                not_applied_total_price = 0
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.po_line_id.product_id.id == pro.id:
                            not_applied_total_price += po_line.total_price
                # cost distribution to specific products ============
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.po_line_id.product_id.id == pro.id:
                            not_applied_avg_amount = data.total_amount / not_applied_total_price
                            not_applied_qty = po_line.total_price
                            not_applied_other_cost = not_applied_qty * not_applied_avg_amount
                            if po_line.latest_other_cost:
                                po_line.latest_other_cost += not_applied_other_cost
                            else:
                                po_line.latest_other_cost = not_applied_other_cost

            # for all particulars who don't have any products and not cost applied =============.no product_ids
            elif data.po_cost_line_id.is_calculate and not data.po_cost_line_id.is_other_cost_apply and not data.product_ids:
                # sum all product qty
                not_applied_total_price = 0
                for po_line in self.po_ref_ids:
                    not_applied_total_price += po_line.total_price
                # cost distribution to all products
                for po_line in self.po_ref_ids:
                    not_applied_avg_amount = data.total_amount / not_applied_total_price
                    not_applied_qty = po_line.total_price
                    not_applied_other_cost = not_applied_qty * not_applied_avg_amount
                    if po_line.latest_other_cost:
                        po_line.latest_other_cost += not_applied_other_cost
                    else:
                        po_line.latest_other_cost = not_applied_other_cost

        # checking particulars and distribute costs === is_other_cost_apply == all
        for data in self.po_cost_ref_ids:
            # for all specific particulars who have products ============
            if data.po_cost_line_id.is_calculate and data.product_ids:
                # sum specific product qty
                total_specific_product_qty = 0
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.po_line_id.product_id.id == pro.id:
                            total_specific_product_qty += po_line.total_price
                # cost distribution to specific products
                for pro in data.product_ids:
                    for po_line in self.po_ref_ids:
                        if po_line.po_line_id.product_id.id == pro.id:
                            avg_amount = data.total_amount / total_specific_product_qty
                            applied_qty = po_line.total_price
                            other_cost = applied_qty * avg_amount
                            if po_line.other_cost:
                                po_line.other_cost += other_cost
                            else:
                                po_line.other_cost = other_cost

            # for all particulars who don't have any products. =================
            elif data.po_cost_line_id.is_calculate and not data.product_ids:
                # sum all product qty
                total_without_specific_product_qty = 0
                for po_line in self.po_ref_ids:
                    total_without_specific_product_qty += po_line.total_price
                # cost distribution to all products =============
                for po_line in self.po_ref_ids:
                    avg_amount = data.total_amount / total_without_specific_product_qty
                    applied_qty = po_line.total_price
                    other_cost = applied_qty * avg_amount
                    if po_line.other_cost:
                        po_line.other_cost += other_cost
                    else:
                        po_line.other_cost = other_cost

            # reset is_calculate and is_other_cost_apply in head
            if data.po_cost_line_id.is_calculate:
                amount = data.po_cost_line_id.total_amount
                total_amount += amount
                data.update({'is_calculate': True})
            if data.po_cost_line_id.is_other_cost_apply:
                data.update({'is_other_cost_apply': True})

        self.write({'total_amount': total_amount,'name': po_obj.name})

        # COST_GAP_INSTRUMENT begin
        for line in po_obj.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, latest_other_cost=%s, qty_received=%s, line_other_cost=%s, fixed_cost=%s} | out={std=%s, other=%s}',
                'after', 'cost_distribution_by_amount', po_obj.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, line.latest_other_cost, line.qty_received, line.other_cost, line.fixed_cost,
                product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end

        return {
            'name': _('PO Cost Distribution'),
            'context': self.env.context,
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'po.cost.distribution.wizard',
            'res_id': self.id,
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }

    def action_enable_edit_fixed_cost(self):
        self.is_editable = True
        for rec in self:
            rec.is_editable = True

        self.update_list()
        return {
            'name': _('PO Cost Distribution'),
            'context': self.env.context,
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'po.cost.distribution.wizard',
            'res_id': self.id,
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }

    def action_disable_edit_fixed_cost(self):

        self.update_list()
        self.is_editable = False
        for rec in self:
            rec.is_editable = False

        return {
            'name': _('PO Cost Distribution'),
            'context': self.env.context,
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'po.cost.distribution.wizard',
            'res_id': self.id,
            'view_id': False,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }

    def update_list(self):
        if len(self.po_cost_ref_ids) < 1:
            raise UserError(
                _("Warning! No PO Cost line!.")
            )
        total_amount = 0
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)
        for data in self.po_cost_ref_ids:
            if data.po_cost_line_id.is_calculate == True:
                amount = data.po_cost_line_id.total_amount
                total_amount += amount
                data.update({'is_calculate': True})

        self.write({'total_amount': total_amount,'name': po_obj.name})

    def distribute_cost_amount_in_po_line(self):
        # COST_GAP_INSTRUMENT begin
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)
        for line in po_obj.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, latest_other_cost=%s, qty_received=%s, line_other_cost=%s, fixed_cost=%s} | out={std=%s, other=%s}',
                'before', 'cost_distribution_apply_to_po_line', po_obj.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, line.latest_other_cost, line.qty_received, line.other_cost, line.fixed_cost,
                product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end
        if len(self.po_cost_ref_ids) < 1:
            raise UserError(
                _("Warning! No PO Cost line!.")
            )
        po_id = self.env.context.get('active_id')
        po_obj = self.env['purchase.order'].browse(po_id)
        total_amount_without_applied = 0
        for data in self.po_cost_ref_ids:
            if data.po_cost_line_id.is_calculate and not data.po_cost_line_id.is_other_cost_apply:
                amount = data.po_cost_line_id.total_amount
                total_amount_without_applied += amount
            pro_ids = []
            for rec in data.product_ids:
                pro_ids.append(rec.id)
            data.po_cost_line_id.product_ids = [(6, 0, pro_ids)]

        # if total_po_cost_particular != format(total_po_cost_distribution, ".1f"):
        #     raise UserError(
        #         _("Particular Cost And Distribution Cost Is Not Same!.")
        #     )
        # query = """ UPDATE purchase_order SET is_cost_distribution_apply = True WHERE id = %s """
        # self.env.cr.execute(query, [po_id])
        latest_other_cost = 0
        for line in self.po_ref_ids:
            avg_cost = line.other_cost/line.quantity
            line.po_line_id.other_cost = line.other_cost
            line.po_line_id.other_cost_rate = avg_cost
            line.po_line_id.latest_other_cost = line.latest_other_cost
            latest_other_cost += line.latest_other_cost
            # query = """ UPDATE purchase_order_line SET other_cost = %s , other_cost_rate = %s WHERE id = %s and order_id = %s """
            # self.env.cr.execute(query, [line.other_cost, avg_cost, line.po_line_id.id, po_id])\

        # if float("{0:.2f}".format(latest_other_cost)) == float("{0:.2f}".format(total_amount_without_applied)):
        po_obj.is_cost_distribution_apply = True
        # COST_GAP_INSTRUMENT begin
        for line in po_obj.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s, latest_other_cost=%s, qty_received=%s, line_other_cost=%s, fixed_cost=%s} | out={std=%s, other=%s}',
                'after', 'cost_distribution_apply_to_po_line', po_obj.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, line.latest_other_cost, line.qty_received, line.other_cost, line.fixed_cost,
                product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end


class OtherCostLine(models.TransientModel):
    _name = 'po.cost.distribution.particular.wizard'
    _description = 'Purchase Order Other Cost Distribution'
    
    head_id = fields.Many2one('po.cost.distribution.wizard', required=True, ondelete='cascade')
    po_id = fields.Many2one('purchase.order', required=True, ondelete='cascade')
    
    po_cost_line_id = fields.Many2one('purchase.order.cost.line')
    total_amount = fields.Float(string='Amount', default=0)
    actual_amount = fields.Float(default=0)
    is_calculate = fields.Boolean(string="Is Calculate?", readonly=True)
    is_other_cost_apply = fields.Boolean(string="Is Other Cost Apply?", readonly=True)

    @api.model
    def _set_product(self):
        po_id = self.env.context.get('active_id')
        po_line_obj = self.env['purchase.order.line'].search([('order_id', '=', po_id)])
        product_ids=[]
        for rec in po_line_obj:
            product_ids.append(rec.product_id.id)
        return [('id', 'in', product_ids)]

    product_ids = fields.Many2many('product.product', domain=_set_product)

    # @api.model
    # def create(self, vals):
    #     csl = super(OtherCostLine, self).create(vals)
    #
    #     return csl


class CostDistributionLine(models.TransientModel):
    _name = 'po.cost.distribution.line.wizard'
    _description = 'Purchase Order Cost Distribution'

    head_id = fields.Many2one('po.cost.distribution.wizard')
    po_id = fields.Many2one('purchase.order', required=True, ondelete='cascade')
    is_editable = fields.Boolean(string="Is Editable?", related="head_id.is_editable", store=True)

    po_line_id = fields.Many2one('purchase.order.line', ondelete='cascade',required=True)
    quantity = fields.Float(string='Demand Quantity', default=0)
    qty_received = fields.Float(string='Received Quantity', default=0)
    total_price = fields.Float(string='Total Price', default=0)
    fixed_cost = fields.Float(string='Fixed Cost', default=0)
    other_cost = fields.Float(string='Total Other cost')
    latest_other_cost = fields.Float()
    line_detail_ids = fields.One2many('po.cost.distribution.line.wizard.details', 'head_id', string='Line Details')

    def save_cost_line_details(self):
        po_id = self.env.context.get('active_id')
        po_line = self.env['purchase.order.line'].search([('order_id', '=', po_id), ('id', '!=', self.po_line_id.id)])
        po_cost_line = self.env['purchase.order.cost.line'].search([('po_id', '=', po_id), ('is_calculate', '=', True)]) #po_cost_particular_id
        po_particular_line = self.env['po.line.cost.particular'].search([('po_line_id', '=', self.po_line_id.id)])
        if po_particular_line:
            for rec in po_particular_line:
                self.env.cr.execute("""DELETE FROM po_line_cost_particular WHERE id = %s;""" % (rec.id))

        if not self.line_detail_ids:
            po_particular_line_ids = self.env['po.line.cost.particular'].search([('po_id', '=', po_id)])
            for rec in po_cost_line:
                sums = 0
                for line in po_particular_line_ids:
                    if rec.id == line.po_cost_particular_id:
                        sums += line.cost_amt
                rec.actual_amount = rec.total_amount - sums

        for line in self.line_detail_ids:
            self.env['po.line.cost.particular'].create({
                'po_id': po_id,
                'po_line_id': self.po_line_id.id,
                'po_cost_particular_id': line.po_cost_line_id.id,
                'total_amount': line.total_amount,
                'cost_amt': line.cost_amt,
            })
            po_particular_line_costs = self.env['po.line.cost.particular'].search([('po_id', '=', po_id),
                                       ('po_cost_particular_id', '=', line.po_cost_line_id.id)])
            actual_cost = sum([rec.cost_amt for rec in po_particular_line_costs])
            line.po_cost_line_id.actual_amount = line.po_cost_line_id.total_amount - actual_cost

        total_po_fixed_cost = 0
        total_po_particular_cost = 0
        wizard_line_cost = 0
        for rec in po_line:
            total_po_fixed_cost += rec.fixed_cost
        for rec in po_cost_line:
            total_po_particular_cost += rec.total_amount
        calculated_cost = total_po_particular_cost - total_po_fixed_cost
        # sum(line.line_detail_ids.mapped('total_amount'))

        # checking previous particular amount and total amount validations
        for line in self.line_detail_ids:
            previous_amount = 0
            po_particular_obj = self.env['po.line.cost.particular'].search(
                [('po_id', '=', po_id), ('po_cost_particular_id', '=', line.po_cost_line_id.po_cost_particular_id.id)])
            for rec in po_particular_obj:
                previous_amount += rec.cost_amt

            cost_amt = line.cost_amt
            amount = line.total_amount
            wizard_line_cost += cost_amt
            if previous_amount > amount:
                raise UserError(
                    _("Warning! Cost Amount can not be greater than Total Amount of '%s' ") % line.po_cost_line_id.po_cost_particular_id.name
                )
            if cost_amt > amount:
                raise UserError(
                    _("Warning! Cost Amount can not be greater than Total Amount of '%s'.") % line.po_cost_line_id.po_cost_particular_id.name
                )
        if wizard_line_cost > calculated_cost:
            raise UserError(
                _("Warning! Cost Amount can not be greater than Particular Total Amount.")
            )

        pcdw_data = self.env['po.cost.distribution.wizard'].create({
            'po_id': po_id,
            'is_editable': True,
        })

        distribution_line = self.env['po.cost.distribution.line.wizard.details'].search([('po_line_id', '=', self.po_line_id.id)])
        if distribution_line:
            for rec in distribution_line:
                self.env.cr.execute("""DELETE FROM po_cost_distribution_line_wizard_details WHERE id = %s;""" % (rec.id))

        for rec in pcdw_data.po_ref_ids:
            if rec.po_line_id.id == self.po_line_id.id:
                for line in self.line_detail_ids:
                    self.env['po.cost.distribution.line.wizard.details'].create({
                        'head_id': rec.id,
                        'po_line_id': self.po_line_id.id,
                        'po_cost_line_id': line.po_cost_line_id.id,
                        'cost_amt': line.cost_amt,
                        'total_amount': line.po_cost_line_id.total_amount,
                    })

        amount = 0
        for line in self:
            amount = sum(line.line_detail_ids.mapped('cost_amt'))
            line.write({'fixed_cost': amount})
        po_line = self.env['purchase.order.line'].search([('order_id', '=', po_id)])

        for rec in po_line:
            for line in pcdw_data.po_ref_ids:
                if rec.id == line.po_line_id.id:
                    line.write({'fixed_cost': rec.fixed_cost, 'latest_other_cost': rec.fixed_cost, 'other_cost': rec.fixed_cost})

        for line in pcdw_data.po_ref_ids:
            if self.po_line_id == line.po_line_id:
                line.write({'fixed_cost': amount, 'latest_other_cost': amount, 'other_cost': amount})

        query = """ UPDATE purchase_order_line SET fixed_cost = %s, latest_other_cost = %s, other_cost = %s WHERE id = %s and order_id = %s """
        self.env.cr.execute(query, [amount, amount, amount, self.po_line_id.id, po_id])

        view_id = self.env.ref('custom_purchase_order_lc.cost_distribution_form').id
        return {
            'name': _('PO Cost Distribution'),
            'context': self.env.context,
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'po.cost.distribution.wizard',
            'res_id': pcdw_data['id'],
            'view_id': view_id,
            'type': 'ir.actions.act_window',
            'views': [(False, 'form')],
            'target': 'new',
        }

    def action_split_cost(self):
        action_ctx = dict(self.env.context)
        view_id = self.env.ref('custom_purchase_order_lc.cost_distribution_line_details_form').id
        return {
            'name': _('Cost Line Details'),
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'po.cost.distribution.line.wizard',
            'views': [(view_id, 'form')],
            'view_id': view_id,
            'target': 'new',
            'res_id': self.ids[0],
            'context': action_ctx
            }


class CostDistributionLineDetails(models.TransientModel):
    _name = 'po.cost.distribution.line.wizard.details'
    _description = 'Cost Distribution Line Details'
    _rec_name = "total_amount"

    head_id = fields.Many2one('po.cost.distribution.line.wizard', ondelete='cascade')
    po_line_id = fields.Many2one('purchase.order.line', related="head_id.po_line_id", store=True)
    pos_id = fields.Many2one('purchase.order',related="head_id.po_id")
    po_cost_line_id = fields.Many2one('purchase.order.cost.line', domain="[('po_id','=',pos_id)]", required=True,
                                      ondelete='cascade')
    total_amount = fields.Float(default=0, compute='_compute_total_amount', string='Total Amount',  readonly=True, store=True)
    cost_amt = fields.Float(string='Cost', default=0)

    @api.depends('po_cost_line_id')
    def _compute_total_amount(self):
        for rec in self:
            rec.total_amount = rec.po_cost_line_id.total_amount

    @api.constrains('head_id', 'po_cost_line_id')
    def _check_unique_constraint_name(self):
        for rec in self:
            msg = 'PO Cost Particular Details "%s"' % rec.po_cost_line_id.name
            envobj = self.env['po.cost.distribution.line.wizard.details']
            conditionlist = [('head_id', '=', rec.head_id.id), ('po_cost_line_id', '=', rec.po_cost_line_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)


