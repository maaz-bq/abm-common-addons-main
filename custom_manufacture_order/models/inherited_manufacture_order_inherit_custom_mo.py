import logging

from odoo import models,exceptions, fields, api,_
from odoo.addons.helper import validator
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class InheritedMRPOrderCustomMRP(models.Model):
    _inherit = 'mrp.production'

    is_requisition = fields.Boolean(default=False, string="Requisition Created?", copy=False)
    req_ref_id = fields.Many2one('requisition.requisition', string="Requisition", copy=False, ondelete="set null")
    mo_location_src_id = fields.Many2one(
        'stock.location', 'Components Location',
        readonly=True,
        domain="[('usage','=','internal'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        states={'draft': [('readonly', False)]}, check_company=True)
    remarks = fields.Text(string="Remarks")
    total_other_cost = fields.Float(string="Total Other Cost", default=0, compute='_compute_total_other_cost', store=True)
    other_cost = fields.Float(string="Other Cost", default=0, store=True)
    wc_table_line_ids = fields.One2many('mo.work.center.table', 'mrp_production_id', string='Work Center Table')

    mo_other_cost_debit_acc_id = fields.Many2one('account.account', string='Debit Account',
                                               related='location_dest_id.other_cost_debit_account_id')
    mo_other_cost_credit_acc_id = fields.Many2one('account.account', string='Credit Account',
                                                related='location_dest_id.other_cost_credit_account_id')
    mo_date = fields.Date(string="Production Date", copy=False)

    @api.depends('wc_table_line_ids')
    def _compute_total_other_cost(self):
        if self.wc_table_line_ids:
            amnt = 0
            for rec in self.wc_table_line_ids:
                amnt += rec.total
            self.total_other_cost = amnt

    # @api.model
    # def _get_default_location_src_id(self):
    #     print('xxxxxxxxxxxxxxxxxxxxxxxxxx')
    #     location = False
    #     company_id = self.env.context.get('default_company_id', self.env.company.id)
    #     if self.env.context.get('default_picking_type_id'):
    #         location = self.env['stock.picking.type'].browse(self.env.context['default_picking_type_id']).default_location_src_id
    #     if not location:
    #         location = 15
    #     return location and location.id or False
    #
    # @api.onchange('location_src_id', 'move_raw_ids', 'routing_id')
    # def _onchange_location(self):
    #     print('ccccccccccccccccccc')
    #     source_location = self.location_src_id
    #     self.move_raw_ids.update({
    #         'warehouse_id': source_location.get_warehouse().id,
    #         'location_id': source_location.id,
    #     })

    @api.model
    def default_get(self, fields_list):
        defaults = super(InheritedMRPOrderCustomMRP, self).default_get(fields_list)
        user_pool = self.env['res.users']
        user = user_pool.browse(self._uid)
        work_location_id = user.work_location_id
        # if work_location_id == False:
        #     company_id = self.env.context.get('default_company_id', self.env.company.id)
        #     work_location_id = self.env['stock.warehouse'].search([('company_id', '=', company_id)], limit=1).lot_stock_id
        defaults['location_src_id'] = work_location_id.id
        defaults['mo_location_src_id'] = work_location_id.id
        # else:
        #     defaults['mo_location_src_id'] = work_location_id
        return defaults

    @api.onchange('product_id')
    def _onchange_product_id(self):
        super(InheritedMRPOrderCustomMRP, self).onchange_product_id()
        if self.routing_id.routing_table_line_ids:
            table_ids = []
            for rec in self.routing_id.routing_table_line_ids:
                table_ids.append((0, 0, {'table_id': rec.table_id.id}))
            if table_ids:
                self.update({'wc_table_line_ids': table_ids})

    @api.onchange('location_src_id', 'move_raw_ids', 'routing_id')
    def _onchange_location(self):
        if self.location_src_id:
            for rec in self.move_raw_ids:
                print(rec.warehouse_id)
                if rec.product_id:
                    available_qty = rec.product_id.with_context(
                        {'location': self.location_src_id.id}).qty_available
                    rec.components_available_stock = available_qty
                else:
                    rec.components_available_stock = 0

    # check availability
    def action_assign(self):
        res = super(InheritedMRPOrderCustomMRP, self).action_assign()
        for rec in self.move_raw_ids:
            if rec.product_id:
                available_qty = rec.product_id.with_context(
                    {'location': self.location_src_id.id}).qty_available
                rec.components_available_stock = available_qty

        if self.reservation_state in ('confirmed', 'assigned'):
            for rec in self.move_raw_ids:
                if rec.components_available_stock < rec.product_uom_qty:
                    raise UserError(_("Product stock out. Please Do Requisition First."))
        return res

    # plan button
    def button_plan(self):
        res = super(InheritedMRPOrderCustomMRP, self).button_plan()
        for rec in self.move_raw_ids:
            if rec.product_id:
                available_qty = rec.product_id.with_context(
                    {'location': self.location_src_id.id}).qty_available
                rec.components_available_stock = available_qty

        for rec in self.move_raw_ids:
            if rec.components_available_stock < rec.product_uom_qty:
                raise UserError(_("Product stock out. Please Do Requisition First."))
        return res

    # produce button
    def open_produce_product(self):
        res = super(InheritedMRPOrderCustomMRP, self).open_produce_product()
        for rec in self.move_raw_ids:
            if rec.product_id:
                available_qty = rec.product_id.with_context(
                    {'location': self.location_src_id.id}).qty_available
                rec.components_available_stock = available_qty

        for rec in self.move_raw_ids:
            if rec.components_available_stock < rec.product_uom_qty:
                raise UserError(_("Product stock out. Please Do Requisition First."))
        return res
    
    def check_stock_availability(self):
        for rec in self.move_raw_ids:
            if rec.product_id:
                available_qty = rec.product_id.with_context(
                    {'location': self.location_src_id.id}).qty_available
                rec.components_available_stock = available_qty

        for rec in self.move_raw_ids:
            if rec.components_available_stock < rec.product_uom_qty:
                raise UserError(_("Product stock out. Please Do Requisition First."))

    def action_create_requisition(self):
        button_name = self.env.context.get('button_name')
        operation_types = self.user_id.operation_types.id
        work_location_id = self.location_src_id.id
        src_location_id = self.env['stock.warehouse'].search([('company_id', '=', self.env.user.company_id.id)], limit=1).lot_stock_id
        user_id = self.user_id.id
        # creating requisition
        parentData = self.env['requisition.requisition'].create({
            'state': 'draft',
            'user_id': user_id,
            'source_location': src_location_id.id,
            'destination_location': work_location_id,
            'operation_types': operation_types,
            'is_mrp': True,
        })
        reqId = parentData['id']
        if button_name == 'demand':
            for data in self.move_raw_ids:
                demand_qty = data.product_uom_qty
                self.env['requisition.product.line'].create({
                    'requisition_id': reqId,
                    'demand_qty': demand_qty,
                    'issued_qty': demand_qty,
                    'state': 'draft',
                    'product_id': data.product_id.id,
                    'product_uom': data.product_id.uom_id.id,
                    'user_id': user_id,
                })
        else:
            for data in self.move_raw_ids:
                if data.components_available_stock < data.product_uom_qty:
                    demand_qty = data.product_uom_qty - data.components_available_stock
                    print(demand_qty)
                    self.env['requisition.product.line'].create({
                        'requisition_id': reqId,
                        'demand_qty': demand_qty,
                        'issued_qty': demand_qty,
                        'state': 'draft',
                        'product_id': data.product_id.id,
                        'product_uom': data.product_id.uom_id.id,
                        'user_id': user_id,
                    })
        parentData.action_confirm()
        query = """ UPDATE requisition_requisition SET mrp_ref_id = %s WHERE id = %s """
        self.env.cr.execute(query, [self.id, reqId])
        self.req_ref_id = reqId
        self.is_requisition = True

    def _create_account_move_lines_other_cost(self, stock_move_ids):
        for stock_move in stock_move_ids:
            if not stock_move.product_id.other_cost:
                continue
            
            line_val_list=[]
            other_cost = stock_move.product_id.other_cost * stock_move.product_uom_qty

            for account_move in stock_move.account_move_ids:
                for account_move_line in stock_move.account_move_ids.line_ids:
                    if account_move_line.debit > 0:
                        line_val_list.append((0,0,{
                            'id':account_move_line.id,
                            'debit': other_cost,
                            'name': account_move_line.name,
                            'account_id': account_move_line.account_id.id,
                            'credit': 0,
                            'partner_id': account_move_line.partner_id.id,
                            'location_id':stock_move.location_id.id
                        }))
                        
                    if account_move_line.credit > 0:
                        line_val_list.append((0,0,{
                            'id':account_move_line.id,
                            'credit': other_cost,
                            'name': account_move_line.name,
                            'account_id': account_move_line.account_id.id,
                            'debit': 0,
                            'partner_id': account_move_line.partner_id.id,
                            'location_id':stock_move.location_id.id
                        }))
                
                if len(line_val_list)>=2:
                    account_move.write({
                        'line_ids': line_val_list
                    })

    def button_mark_done(self):
        self.ensure_one()
        # COST_GAP_INSTRUMENT begin
        product = self.product_id
        if product:
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={mo_id=%s, product_qty=%s, mo_other_cost=%s, state=%s} | out={}',
                'before', 'mo_button_mark_done', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                self.id, self.product_qty, self.other_cost, self.state,
            )
        # COST_GAP_INSTRUMENT end
        self._check_company()
        for wo in self.workorder_ids:
            if wo.time_ids.filtered(lambda x: (not x.date_end) and (x.loss_type in ('productive', 'performance'))):
                raise UserError(_('Work order %s is still running') % wo.name)
        self._check_lots()

        """
        * CALCULATE raw_product_other_cost AND total_by_product_cost
        * raw_product_other_cost SHOULD ADD WITH FG COST and SUBTRACT total_by_product_cost FROM FG COST
        * _cal_price METHOD TAKES CARE FG price_unit
        """

        by_product_stock_moves = self.move_finished_ids.filtered(lambda stock_move: stock_move.product_id.id != self.product_id.id)

        total_by_product_cost = 0.0
        raw_product_other_cost = 0.0

        for by_product in by_product_stock_moves:
            total_by_product_cost += (by_product.product_id.standard_price + by_product.product_id.other_cost) * by_product.product_uom_qty

        for raw_product in self.move_raw_ids:
            raw_product_other_cost += (raw_product.product_id.other_cost) * raw_product.product_uom_qty

        self.other_cost = raw_product_other_cost - total_by_product_cost

        self.post_inventory()

        self._create_account_move_lines_other_cost(by_product_stock_moves)
        self._create_account_move_lines_other_cost(self.move_raw_ids)

        # Moves without quantity done are not posted => set them as done instead of canceling. In
        # case the user edits the MO later on and sets some consumed quantity on those, we do not
        # want the move lines to be canceled.
        (self.move_raw_ids | self.move_finished_ids).filtered(lambda x: x.state not in ('done', 'cancel')).write({
            'state': 'done',
            'product_uom_qty': 0.0,
        })

        # COST_GAP_INSTRUMENT begin
        product = self.product_id
        if product:
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={mo_id=%s, mo_other_cost=%s} | out={std=%s, other=%s, state=%s}',
                'after', 'mo_button_mark_done', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                self.id, self.other_cost,
                product.standard_price, product.other_cost, self.state,
            )
        # COST_GAP_INSTRUMENT end
        
        return self.write({'date_finished': fields.Datetime.now()})

    def _all_internal_qty(self, product_id):
        stock_rows = self.env['stock.quant'].search([('product_id', '=', product_id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')])
        all_internal_total_qty = 0
        for data in stock_rows:
            all_internal_total_qty += data.quantity
        return all_internal_total_qty
    
    def _cal_price(self, consumed_moves):
        """Set a price unit on the finished move according to `consumed_moves`.
        """
        # COST_GAP_INSTRUMENT begin
        product = self.product_id
        if product:
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={mo_id=%s, consumed_move_ids=%s, mo_other_cost=%s, '
                'extra_cost=%s} | out={}',
                'before', 'mo_cal_price', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                self.id, consumed_moves.ids, self.other_cost, self.extra_cost,
            )
        # COST_GAP_INSTRUMENT end
        super(InheritedMRPOrderCustomMRP, self)._cal_price(consumed_moves)
        work_center_cost = 0
        finished_move = self.move_finished_ids.filtered(lambda x: x.product_id == self.product_id and x.state not in ('done', 'cancel') and x.quantity_done > 0)
        if finished_move:
            finished_move.ensure_one()
            for work_order in self.workorder_ids:
                time_lines = work_order.time_ids.filtered(lambda x: x.date_end and not x.cost_already_recorded)
                duration = sum(time_lines.mapped('duration'))
                time_lines.write({'cost_already_recorded': True})
                work_center_cost += (duration / 60.0) * work_order.workcenter_id.costs_hour
            if finished_move.product_id.cost_method in ('fifo', 'average'):
                qty_done = finished_move.product_uom._compute_quantity(finished_move.quantity_done, finished_move.product_id.uom_id)
                extra_cost = self.extra_cost * qty_done
                # ADD other_cost
                finished_move.price_unit = (sum([-m.stock_valuation_layer_ids.value for m in consumed_moves.sudo()]) + work_center_cost + extra_cost + self.other_cost) / qty_done
                qty_before_done = self._all_internal_qty(finished_move.product_id.id)
                finished_move.product_id.other_cost = self.env['stock.picking']._average_other_cost(finished_move.product_id.other_cost,qty_before_done, finished_move.other_cost, qty_done)
                # UPDATE other_cost ON STOCK QUANT
                stock_rows = self.env['stock.quant'].search([('product_id', '=', finished_move.product_id.id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')])
                for row in stock_rows:
                    row._set_other_cost_on_stock_quant(finished_move.product_id.other_cost)
        # COST_GAP_INSTRUMENT begin
        product = self.product_id
        if product:
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={mo_id=%s, consumed_move_ids=%s} | '
                'out={std=%s, other=%s, fg_price_unit=%s}',
                'after', 'mo_cal_price', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                self.id, consumed_moves.ids,
                product.standard_price, product.other_cost,
                finished_move.price_unit if finished_move else None,
            )
        # COST_GAP_INSTRUMENT end
        return True


class WorkCenterTable(models.Model):
    _name = 'mo.work.center.table'
    _description = 'Work Center Table'
    _rec_name = 'table_id'

    mrp_production_id = fields.Many2one('mrp.production', string='Production Ref', required=True)
    table_id = fields.Many2one('work.center.table.config', string='Table')
    employee_id = fields.Many2one('hr.employee', string='Employee')
    wages = fields.Float(string="Wages", default=0, help='Average of Employee per day salary/assigned task')
    overhead = fields.Float(string="Overhead", default=0, help='External cost')
    total = fields.Float(string="Total", default=0)

    @api.onchange('wages', 'overhead')
    def _onchange_wages_overhead(self):
        if self.wages or self.overhead:
            self.total = self.wages + self.overhead

    @api.constrains('table_id', 'mrp_production_id')
    def _check_unique_employee_id(self):
        for rec in self:
            msg = 'Table "%s"' % rec.table_id.name
            envobj = self.env['mo.work.center.table']
            conditionlist = [('table_id', '=', rec.table_id.id), ('mrp_production_id', '=', rec.mrp_production_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    @api.constrains('wages', 'overhead')
    def _check_negative(self):
        for rec in self:
            if rec.wages < 0.0:
                raise exceptions.ValidationError(_('Wages must be positive!'))
            if rec.overhead < 0.0:
                raise exceptions.ValidationError(_('Overhead must be positive!'))
