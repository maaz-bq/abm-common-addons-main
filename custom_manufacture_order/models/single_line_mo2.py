import logging
from datetime import datetime, timedelta
from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.helper import validator
import pandas as pd
import itertools

_logger = logging.getLogger(__name__)

class SingleLineMo2Head(models.Model):
    _name = 'single.line.mo2.head'
    _description = 'Material Conversion'
    _rec_name = 'code'
    _order = 'code desc'
    
    code = fields.Char('Code', default='')
    location_id = fields.Many2one('stock.location', required=True, string='Production Location', domain="[('usage','=','internal'),('state','=','done')]",
                                              default=lambda self:self.env['stock.warehouse'].search([('company_id', '=', self.env.user.company_id.id)], limit=1).lot_stock_id)
    date = fields.Date(string='Date', required=True)    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string="State", default='draft', copy=False)
    
    rm_line_ids = fields.One2many('single.line.mo.rm.line', 'head_id', string="Raw Materials")
    
    fg_line_ids = fields.One2many('single.line.mo.fg.line', 'head_id', string="Finish Products")
    
    is_distribute = fields.Boolean(default=False)
    is_rm_calculate = fields.Boolean(default=False)
    
    production_consume_amt = fields.Float(compute="_compute_line_production_cost_amt", store=True, string="Production Cost (RM)")
    production_cost_amt = fields.Float(compute="_compute_line_production_cost_amt", store=True, string="Production Cost (FG)")
    production_diff_amt = fields.Float(compute="_compute_consum_cost", string="Cost Diff.(RM-FG)")
    total_damage_amt = fields.Float(compute="_compute_line_production_cost_amt", store=True,
                                          string="Total Damage (RM)")

    fg_line_total_qty = fields.Integer(compute="_compute_line_total_qty", store=True, string="Finish Product Qty")
    
    output_account_id = fields.Many2one('account.account', string='WIP/Output Account', domain="[('is_wip_acc', '=', True)]", default=lambda self: self.env['account.account'].search([('is_wip_acc', '=', True)], limit=1), help="Set Flag in Chart of accounts") 
    
    scrap_location_id = fields.Many2one('stock.location', string='Damage Location', domain="[('scrap_location', '=', True),('state','=','done')]",
                                              default=lambda self:self.env['stock.location'].search([('scrap_location', '=', True),('state','=','done')], limit=1).id)

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'The code must be unique.'),
    ]
    
    
    @api.onchange('production_cost_amt','fg_line_total_qty')
    def _onchange_cost_amt(self):
        #self.is_distribute = False  
        self.is_rm_calculate = False
        
    @api.depends(
        'rm_line_ids.production_cost_amt',
        'rm_line_ids.damage_cost_amt',
        'fg_line_ids.cost_amt',
    )
    def _compute_line_production_cost_amt(self):
        for rec in self:
            rec.production_consume_amt = round(sum(rec.rm_line_ids.mapped('production_cost_amt')), 2)
            rec.production_cost_amt = round(sum(rec.fg_line_ids.mapped('cost_amt')), 2)
            rec.total_damage_amt = round(sum(rec.rm_line_ids.mapped('damage_cost_amt')), 2)

    @api.depends("production_consume_amt","production_cost_amt")
    def _compute_consum_cost(self):
        for rec in self:
            rec.production_diff_amt = (rec.production_consume_amt-rec.production_cost_amt)
            
            
    @api.depends("fg_line_ids")
    def _compute_line_total_qty(self):
        for rec in self:            
            rec.fg_line_total_qty = sum(rec.fg_line_ids.mapped('qty'))
            #rec.production_cost_amt = round(sum(rec.fg_line_ids.mapped('cost_amt')),2)
            
    def action_back_to_draft(self):
        for records in self:
            records.state = 'draft'
            
    def action_confirm(self):
        self.ensure_one()
        for rec in self:
            #rec.action_cost_distribute()
            if rec.is_rm_calculate == False:
                rec.action_rm_calculate()
                
            # Refresh only costs/prices (do not recreate RM lines),
            # so any manually adjusted RM qty/production_qty are preserved.
            rec.action_rm_refresh_costs()
            
            rec.action_chk_availability()
            rec.action_distribute_fg_damage_amt()

            for rmrow in rec.rm_line_ids:
                if rmrow.qty > rmrow.available_stock:
                    raise ValidationError("RM Consume Quantity can not be greater than On Hand Stock of '%s'!") %(rmrow.product_id.name)
            
            rec.state = 'confirm'
            rec.code = self.env['ir.sequence'].get('single_line_mo_code')
            
    def action_chk_availability(self):
        for rec in self.rm_line_ids:
            rec.available_stock = rec.product_id.with_context({'location': rec.head_id.location_id.id}).qty_available
            if rec.qty > rec.available_stock:
                raise ValidationError(_("RM Quantity can not be greater than RM On Hand Stock of '%s' !!!" %(rec.product_id.name)))
            else:
                pass

    def action_distribute_fg_damage_amt(self):
        if self.production_cost_amt > 0 and self.total_damage_amt > 0:
            for rec in self.fg_line_ids:
                rec.damage_cost_amt = round((self.total_damage_amt * rec.cost_amt)/self.production_cost_amt,2)


    def action_cancel(self):
        for records in self:
            records.state = 'cancel'
    
    def unlink(self):
        for rec in self:
            if rec.state != 'draft':
                raise ValidationError(_('Delete allowed only draft record !!!'))
        return super(SingleLineMo2Head, self).unlink()
    
    def action_rm_calculate(self):
        self.rm_line_ids.sudo().unlink()
        
        rm_line_obj = self.env['single.line.mo.rm.line'].sudo()
        
        fg_total_qty = sum(self.fg_line_ids.mapped('qty')) or 0
        if fg_total_qty > 0:
            rm_list = []
            for rec in self.fg_line_ids:
                product_id = rec.product_id.id
                fg_qty = rec.qty
                if fg_qty <= 0:
                    continue
                rm_total_cost = 0
                head_rows = self.env['single.line.mo2.std.head'].sudo().search([('product_id', '=', product_id),('state','=','done')], limit=1)
                for fgrec in head_rows:
                    for rmrec in fgrec.rm_line_ids:
                        rm_pid = rmrec.product_id
                        rm_qty = round(fg_qty*rmrec.qty,2)
                        rm_cost = rmrec.product_id.standard_price
                        rm_other_cost = rmrec.product_id.other_cost
                        rm_total_cost += (rm_cost+rm_other_cost)*rm_qty
                        rm_list.append({
                            'rm_pid':rm_pid,
                            'rm_qty':rm_qty
                        })
                
                rm_total_cost = round(rm_total_cost,2)
                fg_cost_price = round(rm_total_cost/fg_qty,2)
                rec.cost_price = fg_cost_price
                #rec.cost_amt = rm_total_cost
            
            
            df =  pd.DataFrame(rm_list)
            df2=df.groupby('rm_pid', as_index=False).sum()
            final_rm_list = df2.to_dict('records')

            for i in range(len(final_rm_list)):
                rm_dict = final_rm_list[i]
                pid_obj = rm_dict['rm_pid']
                pid_rm_qty = rm_dict['rm_qty']
                available_stock = pid_obj.with_context({'location': self.location_id.id}).qty_available

                rm_line_obj.create({
                    'head_id': self.id,
                    'product_id': pid_obj.id,
                    'available_stock': available_stock,
                    'qty': pid_rm_qty,
                    'production_qty': pid_rm_qty
                })
                
            self.is_rm_calculate = True

    def action_rm_refresh_costs(self):
        """
        Refresh unit costs/prices using current product prices,
        but keep existing RM line qty/production_qty intact.
        """
        for rec in self:
            fg_total_qty = sum(rec.fg_line_ids.mapped('qty')) or 0
            if fg_total_qty > 0:
                for fg_line in rec.fg_line_ids:
                    fg_qty = fg_line.qty
                    if fg_qty <= 0:
                        continue

                    rm_total_cost = 0.0
                    head_rows = self.env['single.line.mo2.std.head'].sudo().search(
                        [('product_id', '=', fg_line.product_id.id), ('state', '=', 'done')],
                        limit=1
                    )
                    for fgrec in head_rows:
                        for rmrec in fgrec.rm_line_ids:
                            rm_qty = round(fg_qty * rmrec.qty, 2)
                            rm_cost = rmrec.product_id.standard_price
                            rm_other_cost = rmrec.product_id.other_cost
                            rm_total_cost += (rm_cost + rm_other_cost) * rm_qty

                    rm_total_cost = round(rm_total_cost, 2)
                    fg_line.cost_price = round(rm_total_cost / fg_qty, 2)

            # Force recompute of RM stored computed fields (cost_price/other_cost),
            # without touching qty/production_qty.
            if rec.rm_line_ids:
                rm_lines = rec.rm_line_ids
                rm_lines._compute_product_id()
                rm_lines._compute_cost_amt()
                rm_lines._compute_production_cost_amt()
                rm_lines._compute_damage_cost_amt()

            if rec.fg_line_ids:
                rec.fg_line_ids._compute_cost_amt()

            # Head @api.depends dotted paths cannot be passed to modified() in Odoo 13.
            rec._compute_line_production_cost_amt()
            
    # def action_cost_distribute(self):
    #     head_cost_amt = self.production_cost_amt
    #     line_total_qty = sum(self.fg_line_ids.mapped('qty')) or 0
    #     if line_total_qty > 0 and head_cost_amt > 0:
    #         line_unit_cost = round(head_cost_amt/line_total_qty,2)  
    #         for rec in self.fg_line_ids:
    #             rec.cost_price = line_unit_cost
    #             rec.cost_amt = line_unit_cost * rec.qty
    #
    #         self.is_distribute = True
    
    def action_done(self):
        self.ensure_one()
        # COST_GAP_INSTRUMENT begin
        for rec in self:
            for line in rec.rm_line_ids:
                product = line.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={product_id=%s, line_qty=%s, production_qty=%s, '
                    'damage_qty=%s, line_other=%s} | out={}',
                    'before', 'slmo_material_conversion_rm', rec.code,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    product.id, line.qty, line.production_qty, line.damage_qty, line.other_cost,
                    )
            for line in rec.fg_line_ids:
                product = line.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={product_id=%s, line_qty=%s, cost_price=%s} | out={}',
                    'before', 'slmo_material_conversion_fg', rec.code,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    product.id, line.qty, line.cost_price,
                    )
        # COST_GAP_INSTRUMENT end
        acc_move_obj = self.env['account.move']
        Production = self.env['mrp.production'].sudo()
        stock_move_obj = self.env['stock.move'].sudo()
        stock_move_line_obj = self.env['stock.move.line']

        for rec in self:
            # if rec.is_rm_calculate == False:
            #     rec.action_rm_calculate()
            rec.action_rm_refresh_costs()
            rec.action_chk_availability()
            rec.action_distribute_fg_damage_amt()

            for rmrow in rec.rm_line_ids:
                if rmrow.qty > rmrow.available_stock:
                    raise ValidationError("RM Consume Quantity can not be greater than On Hand Stock of '%s'!") %(rmrow.product_id.name)
            
            reference = rec.code
            
            output_account_id = rec.output_account_id.id if rec.output_account_id else None            
            if not output_account_id:
                raise ValidationError(_("Required Output account!!!"))
            else:
                pass
            
            #---------------
            damage_qty = sum(rec.rm_line_ids.mapped('damage_qty'))
            if damage_qty > 0:
                scrap_location = self.env['stock.location'].search([('scrap_location', '=', True),('state','=','done')], limit=1)
                if not scrap_location:
                    raise ValidationError(_("Required Scrap/Loss location!!!"))
                else:
                    pass
                    
            #--------- Stock Consume
            production_qty = sum(rec.rm_line_ids.mapped('production_qty'))            
            if production_qty > 0:
                production_location = self.env['stock.location'].search([('usage', '=', 'production'),('state','=','done')], limit=1)
                if not production_location:
                    raise ValidationError(_("Required Virtual Production location!!!"))
                else:
                    pass
                    
                #------ RM stock
                for rm_rec in rec.rm_line_ids:
                    move_vals = {
                        'name': reference,
                        'product_id': rm_rec.product_id.id,
                        'product_uom': rm_rec.product_id.uom_id.id,
                        'product_uom_qty': rm_rec.production_qty,
                        'location_id': rec.location_id.id,
                        'location_dest_id': production_location.id,
                        'quantity_done': rm_rec.production_qty,
                        'date': rec.date,
                        'date_expected': rec.date
                    }
                    mo_move_obj = stock_move_obj.create(move_vals)
                    mo_move_obj.sudo()._action_done()
                    if mo_move_obj:
                        mo_move_obj.write({
                                    'date': rec.date
                                })
                        st_mv_line_rows = stock_move_line_obj.search([('move_id', '=', mo_move_obj.id)])
                        if st_mv_line_rows:
                            for st_mv_ln in st_mv_line_rows:
                                st_mv_ln.write({
                                    'date': rec.date
                                })
                        journal_obj = acc_move_obj.search([('stock_move_id', '=', mo_move_obj.id)], limit=1)
                        if journal_obj:
                            journal_obj.button_draft()
                            journal_obj.write({
                                'location_id': rec.location_id.id,
                                'sl_mo_id': rec.id,
                                'date': rec.date
                                })                      
                            
                            line_val_list=[]
                            for row in journal_obj.line_ids:
                                row.location_id = rec.location_id.id                                
                                if row.debit > 0:
                                    row.account_id = output_account_id

                                if rm_rec.other_cost > 0:
                                    if row.debit > 0:
                                        line_val_list.append((0,0,{'id':row.id,
                                                                   'debit':rm_rec.other_cost * rm_rec.production_qty,
                                                                   'name': row.name,
                                                                   'account_id': row.account_id.id,
                                                                   'credit': 0,
                                                                   'partner_id': row.partner_id.id,
                                                                   'location_id':rec.location_id.id
                                                                   }))
                                        
                                    if row.credit > 0:
                                        line_val_list.append((0,0,{'id':row.id,
                                                                   'credit':rm_rec.other_cost * rm_rec.production_qty,
                                                                   'name': row.name,
                                                                   'account_id': row.account_id.id,
                                                                   'debit': 0,
                                                                   'partner_id': row.partner_id.id,
                                                                   'location_id':rec.location_id.id
                                                                   }))
                            if len(line_val_list)>=2:
                                journal_obj.write({
                                    'line_ids': line_val_list
                                    })
                            journal_obj.action_post()
                            
                #------------ Finished Stock
                for fg_rec in rec.fg_line_ids:
                    move_vals = {
                        'name': reference,
                        'product_id': fg_rec.product_id.id,
                        'product_uom': fg_rec.product_id.uom_id.id,
                        'product_uom_qty': fg_rec.qty,
                        'location_id': production_location.id,
                        'location_dest_id': rec.location_id.id,
                        'price_unit': fg_rec.cost_price,
                        'quantity_done': fg_rec.qty,
                        'date': rec.date,
                        'date_expected': rec.date
                    }
                    mo_move_obj2 = stock_move_obj.create(move_vals)
                    mo_move_obj2.sudo()._action_done()
                    all_internal_total_qty = sum(self.env['stock.quant'].search([('product_id', '=', fg_rec.product_id.id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')]).mapped('quantity'))
                    if mo_move_obj2.state == 'done':
                        all_internal_total_qty -= fg_rec.qty
                    # UPDATE other_cost ON PRODUCT
                    fg_rec.product_id.other_cost = self.env['stock.picking']._average_other_cost(fg_rec.product_id.other_cost, all_internal_total_qty, mo_move_obj2.other_cost, fg_rec.qty)
                    # UPDATE other_cost ON STOCK QUANT
                    stock_rows = self.env['stock.quant'].search([('product_id', '=', fg_rec.product_id.id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')])
                    for row in stock_rows:
                        row._set_other_cost_on_stock_quant(fg_rec.product_id.other_cost)
                    if mo_move_obj2:
                        mo_move_obj2.write({
                            'date': rec.date
                        })
                        st_mv_line_rows = stock_move_line_obj.search([('move_id', '=', mo_move_obj2.id)])
                        if st_mv_line_rows:
                            for st_mv_ln in st_mv_line_rows:
                                st_mv_ln.write({
                                    'date': rec.date
                                })

                        journal_obj2 = acc_move_obj.search([('stock_move_id', '=', mo_move_obj2.id)], limit=1)
                        if journal_obj2:
                            journal_obj2.button_draft()
                            journal_obj2.write({
                                'location_id': rec.location_id.id,
                                'sl_mo_id': rec.id,
                                'date': rec.date
                                })                      
                            for row2 in journal_obj2.line_ids:
                                row2.location_id = rec.location_id.id
                                if row2.credit > 0:
                                    row2.account_id = output_account_id
                            journal_obj2.action_post()   
            
            #--------- Damage Journal and stock out
            if damage_qty > 0:
                for dm_rec in rec.rm_line_ids:
                    if dm_rec.damage_qty > 0:
                        scrap_obj = self.env['stock.scrap'].create({
                            'state': 'draft',
                            'name': self.env['ir.sequence'].next_by_code('stock.scrap') or _('New'),
                            'product_id': dm_rec.product_id.id,
                            'product_uom_id': dm_rec.product_id.uom_id.id,
                            'location_id': rec.location_id.id,
                            'scrap_location_id': scrap_location.id,
                            'origin': reference,
                            'scrap_qty': dm_rec.damage_qty,
                            'date_done': rec.date,
                            'order_by_id': self.env.uid or None,
                            'approve_by_id': self.env.uid or None
                        })
                        if scrap_obj:
                            scrap_obj.action_validate()
                            scrap_obj.write({
                                'date_done': rec.date
                            })

                            move_id = scrap_obj.move_id.id if scrap_obj.move_id else None
                            if scrap_obj.move_id:
                                scrap_obj.move_id.write({
                                    'date': rec.date
                                })
                            st_mv_line_rows = stock_move_line_obj.search([('move_id', '=', move_id)])
                            if st_mv_line_rows:
                                for st_mv_ln in st_mv_line_rows:
                                    st_mv_ln.write({
                                        'date': rec.date
                                    })

                            journal_obj = self.env['account.move'].search([('stock_move_id', '=', move_id)], limit=1)
                            if journal_obj:
                                journal_obj.button_draft()                                
                                journal_obj.write({
                                    'location_id': rec.location_id.id,
                                    'ref': reference+' - '+str(journal_obj.ref),
                                    'sl_mo_id': rec.id,
                                    'date': rec.date
                                    })   
                                    
                                for line in journal_obj.line_ids:
                                    if line.debit > 0:
                                        conversion_standard = self.env['single.line.mo2.std.head'].sudo().search([('id', 'in', rec.fg_line_ids.std_head_id.ids), ('rm_line_ids.product_id', '=', line.product_id.id), ('state','=','done')], limit=1)
                                        line.account_id = conversion_standard.damage_account_id.id

                                line_val_list=[] 
                                for row in journal_obj.line_ids:
                                    row.location_id = rec.location_id.id

                                    if dm_rec.other_cost > 0:
                                        if row.debit > 0:
                                            conversion_standard = self.env['single.line.mo2.std.head'].sudo().search([('id', 'in', rec.fg_line_ids.std_head_id.ids), ('rm_line_ids.product_id', '=', row.product_id.id), ('state','=','done')], limit=1)
                                            line_val_list.append((0,0,{'id':row.id,
                                                                        'debit':dm_rec.other_cost * dm_rec.damage_qty,
                                                                        'name': row.name,
                                                                        'account_id': conversion_standard.damage_account_id.id,
                                                                        'credit': 0,
                                                                        'partner_id': row.partner_id.id,
                                                                        'location_id':rec.location_id.id
                                                                        }))
                                            
                                        if row.credit > 0:
                                            line_val_list.append((0,0,{'id':row.id,
                                                                        'credit':dm_rec.other_cost * dm_rec.damage_qty,
                                                                        'name': row.name,
                                                                        'account_id': row.account_id.id,
                                                                        'debit': 0,
                                                                        'partner_id': row.partner_id.id,
                                                                        'location_id':rec.location_id.id
                                                                        }))
                                    if len(line_val_list)>=2:
                                        journal_obj.write({
                                            'line_ids':line_val_list
                                            })
                                journal_obj.action_post()

            # self.is_rm_calculate = True
            rec.state = 'done'
            # COST_GAP_INSTRUMENT begin
            for line in rec.rm_line_ids:
                product = line.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={product_id=%s, line_qty=%s, production_qty=%s} | '
                    'out={std=%s, other=%s}',
                    'after', 'slmo_material_conversion_rm', rec.code,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    product.id, line.qty, line.production_qty,
                    product.standard_price, product.other_cost,
                    )
            for line in rec.fg_line_ids:
                product = line.product_id
                if not product:
                    continue
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={product_id=%s, line_qty=%s, cost_price=%s} | '
                    'out={std=%s, other=%s}',
                    'after', 'slmo_material_conversion_fg', rec.code,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date,
                    product.id, line.qty, line.cost_price,
                    product.standard_price, product.other_cost,
                    )
            # COST_GAP_INSTRUMENT end
            
    def action_account_move_journal(self):
        account_move_obj = self.env['account.move'].search([('sl_mo_id', '=', self.id)])
        if not account_move_obj:
            raise UserError(_('No Journal Entry Found.'))
        action_vals = {
            'name': _('Journal'),
            'domain': [('id', 'in', account_move_obj.ids)],
            'res_model': 'account.move',
            'res_id': False,
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window'
        }
        return action_vals
    
    def action_stock_scrap_entry(self):
        scrap_obj = self.env['stock.scrap'].search([('origin', '=', self.code)])
        if not scrap_obj:
            raise UserError(_('No Scrap Entry Found.'))
        action_vals = {
            'name': _('Scrap'),
            'domain': [('id', 'in', scrap_obj.ids)],
            'res_model': 'stock.scrap',
            'res_id': False,
            'view_mode': 'tree,form',
            'view_id': False,
            'type': 'ir.actions.act_window'
        }
        return action_vals
    def action_stock_moves(self):
        move_obj = self.env['stock.move'].search([('name', '=', self.code)])
        if not move_obj:
            raise UserError(_('No Moves Entry Found.'))
        action_vals = {
            'name': _('Moves'),
            'domain': [('id', 'in', move_obj.ids)],
            'res_model': 'stock.move',
            'res_id': False,
            'view_mode': 'tree',
            'view_id': False,
            'type': 'ir.actions.act_window'
        }
        return action_vals

class SingleLineMoRmLine(models.Model):
    _name = "single.line.mo.rm.line"
    _description = "Material Conversion RM details"
    _rec_name = 'product_id'
    
    head_id = fields.Many2one('single.line.mo2.head', string='MO Head', required=True, ondelete="cascade")
    
    product_id = fields.Many2one('product.product', string='Raw Material', required=True, domain="[('state', '=', 'approve')]")
    product_uom_id = fields.Many2one('uom.uom', 'Unit of Measure', readonly=True, related='product_id.uom_id')
    available_stock = fields.Float(string='On Hand Stock', digits='Product Unit of Measure')
    cost_price = fields.Float('Unit Cost', compute="_compute_product_id", store=True)
    other_cost = fields.Float('Other Cost', compute="_compute_product_id", store=True)    
    qty = fields.Float(default=1, string='Consume Quantity', digits=(12, 2))
    cost_amt = fields.Float('Consume Cost', compute="_compute_cost_amt", store=True)
    stock_account_id = fields.Many2one('account.account', string='Stock Account', compute="_compute_product_id", store=True)
    stock_out_account_id = fields.Many2one('account.account', string='Stock Output Account', compute="_compute_product_id", store=True)
    
    damage_qty = fields.Float(default=0, string='Damage Quantity', digits=(12, 2))
    damage_cost_amt = fields.Float(default=0, string='Damage Cost', compute="_compute_damage_cost_amt", store=True)
    production_qty = fields.Float(default=0, string='Production Quantity', digits=(12, 2))
    production_cost_amt = fields.Float(default=0, string='Production Cost', compute="_compute_production_cost_amt", store=True)
    
    @api.depends("product_id")
    def _compute_product_id(self):
        for rec in self:
            rec.stock_account_id = rec.product_id.categ_id.property_stock_valuation_account_id.id if rec.product_id.categ_id.property_stock_valuation_account_id else None
            rec.stock_out_account_id = rec.product_id.categ_id.property_stock_account_output_categ_id.id if rec.product_id.categ_id.property_stock_account_output_categ_id else None
            rec.cost_price = rec.product_id.standard_price
            rec.other_cost = rec.product_id.other_cost
            
    @api.depends("qty", "production_qty", "cost_price", "other_cost")
    def _compute_cost_amt(self):
        for rec in self:
            rec.cost_amt = (rec.cost_price + rec.other_cost)*rec.qty
            rec.damage_qty = rec.qty-rec.production_qty
            
    @api.depends("production_qty", "cost_price", "other_cost")
    def _compute_production_cost_amt(self):
        for rec in self:            
            rec.production_cost_amt = (rec.cost_price + rec.other_cost)*rec.production_qty
    
    @api.depends("damage_qty", "cost_price", "other_cost")
    def _compute_damage_cost_amt(self):
        for rec in self:            
            rec.damage_cost_amt = (rec.cost_price + rec.other_cost)*rec.damage_qty
            
    # @api.onchange('consume_qty')
    # def _onchange_consume_qty(self):
    #     if self.product_id:
    #         self.damage_qty = self.qty-self.damage_qty
    #         self.production_qty=self.qty-self.damage_qty
    #
    #         self.head_id.is_distribute = False
    
    # @api.onchange('product_id','qty','damage_qty')
    # def _onchange_product_id(self):
    #     if self.product_id:
    #         self.cost_price = self.product_id.standard_price
    #         self.other_cost = self.product_id.other_cost
    #
    #         self.cost_amt = (self.cost_price + self.other_cost)*self.qty            
    #         self.stock_account_id = self.product_id.categ_id.property_stock_valuation_account_id
    #
    #         self.damage_cost_amt = (self.cost_price + self.other_cost)*self.damage_qty
    #         self.production_qty=self.qty-self.damage_qty
    #         self.production_cost_amt = (self.cost_price + self.other_cost)*self.production_qty
    #
    #         self.available_stock = self.product_id.with_context({'location': self.head_id.location_id.id}).qty_available    
    #
    #         self.head_id.is_distribute = False
    
    @api.constrains('qty')
    def _check_negative_qty(self):
        for rec in self:
            if rec.qty <= 0:
                raise ValidationError("RM Consume Quantity can not be 0 or negative!")
            elif rec.qty < rec.production_qty:
                raise ValidationError("Consume Qty can not be less than Production Qty!")
            # elif rec.qty > rec.available_stock:
            #     raise ValidationError("RM Consume Quantity can not be greater than On Hand Stock!")
                
    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):        
        for rec in self:
            msg = 'Product "%s"' % rec.product_id.display_name
            envobj = self.env['single.line.mo.rm.line']
            conditionlist = [('head_id', '=', rec.head_id.id), ('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
            
                  
class SingleLineMoFgLine(models.Model):
    _name = "single.line.mo.fg.line"
    _description = "Material Conversion FG details"
    _rec_name = 'product_id'
    
    def get_product_domain(self):        
        prod_ids = []
        prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done')])
        if prod_std_obj:
            prod_ids=prod_std_obj.mapped('product_id').ids        
        return [('id', 'in', prod_ids)]
        
    head_id = fields.Many2one('single.line.mo2.head', string='MO Head', required=True, ondelete="cascade")
    std_head_id = fields.Many2one('single.line.mo2.std.head', string='Standard Head', ondelete="restrict")

    product_id = fields.Many2one('product.product', string='Product', required=True, domain=get_product_domain)
    product_uom_id = fields.Many2one('uom.uom', 'Unit of Measure', readonly=True, related='product_id.uom_id')
    qty = fields.Integer(default=1, string='Quantity')
    cost_price = fields.Float('Unit Cost')
    cost_amt = fields.Float('Production Cost', compute="_compute_cost_amt", store=True)    
    stock_account_id = fields.Many2one('account.account', string='Stock Account')
    damage_cost_amt = fields.Float(string="Damage Amount")
    sale_order_line_id = fields.Many2one(
        'sale.order.line',
        string='Sale Order',
        domain=lambda self: [('product_id', '=', self.product_id.id)]
    )

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.stock_account_id = self.product_id.categ_id.property_stock_valuation_account_id
            prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done'), ('product_id', '=', self.product_id.id)], order='id DESC', limit=1)
            self.std_head_id = prod_std_obj.id

            sale_order_lines = self.env['sale.order.line'].search([
                ('product_id', '=', self.product_id.id),
                ('state', 'not in', ['done']),
                ('invoice_status', '!=', 'invoiced')
            ])
            incomplete_lines_ids = [sol.id for sol in sale_order_lines if sol.qty_delivered < sol.product_uom_qty]
            return {
                'domain': {
                    'sale_order_line_id': [('id', 'in', incomplete_lines_ids)]
                }
            }

    @api.onchange('qty', 'sale_order_line_id')
    def _onchange_qty(self):
        #self.head_id.is_distribute = False
        if self.sale_order_line_id:
            undelivered_qty = self.sale_order_line_id.product_qty - self.sale_order_line_id.qty_delivered
            if self.qty > undelivered_qty:
                raise ValidationError(_('Given quantity is more than required sale order quantity.'))
        self.head_id.is_rm_calculate = False
    
    @api.depends("qty","cost_price")
    def _compute_cost_amt(self):
        for rec in self:
            rec.cost_amt = (rec.cost_price)*rec.qty
            
    @api.constrains('qty')
    def _check_negative_value(self):
        for rec in self:
            if rec.qty <= 0:
                raise ValidationError("FG Quantity can not be 0 or negative")
    
    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):        
        for rec in self:
            rm_products = rec.head_id.rm_line_ids.mapped('product_id').ids
            if rec.product_id.id in rm_products:
                raise ValidationError("Finish product and Raw Material can not be same!")
            else:
                msg = 'Product "%s"' % rec.product_id.display_name
                envobj = self.env['single.line.mo.fg.line']
                conditionlist = [('head_id', '=', rec.head_id.id), ('product_id', '=', rec.product_id.id)]
                validator.check_duplicate_value(rec, envobj, conditionlist, msg)
    
                
    


