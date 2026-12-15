from datetime import datetime, timedelta
from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.helper import validator


class SingleLineMo2StandardHead(models.Model):
    _name = 'single.line.mo2.std.head'
    _description = 'Material Conversion standard'
    _rec_name = 'product_id'
    _order = 'id desc'
    
    product_id = fields.Many2one('product.product', string='Finish Product', copy=False, required=True, domain="[('state', '=', 'approve')]")
    product_uom_id = fields.Many2one('uom.uom', 'Unit of Measure', readonly=True, related='product_id.uom_id')
    qty = fields.Integer(default=1, string='Quantity')
    damage_account_id = fields.Many2one('account.account', string='Damage Account')
    
    rm_line_ids = fields.One2many('single.line.mo2.std.rm.line', 'head_id', string="Raw Materials")
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string="State", default='draft', copy=False)
    
    def action_back_to_draft(self):
        for records in self:
            records.state = 'draft'
                        
    def action_cancel(self):
        for records in self:
            records.state = 'cancel'
    
    def unlink(self):
        for rec in self:
            if rec.state != 'draft':
                raise ValidationError(_('Delete allowed only draft record !!!'))
        return super(SingleLineMo2StandardHead, self).unlink()
        
    def action_done(self):
        #---------
        self.state = 'done'
    
    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):        
        for rec in self:
            msg = 'Product "%s"' % rec.product_id.display_name
            envobj = self.env['single.line.mo2.std.head']
            conditionlist = [('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
            

class SingleLineMoStdRmLine(models.Model):
    _name = "single.line.mo2.std.rm.line"
    _description = "Material Conversion RM details"
    _rec_name = 'product_id'
    
    head_id = fields.Many2one('single.line.mo2.std.head', string='MO Std Head', required=True, ondelete="cascade")
    
    product_id = fields.Many2one('product.product', string='Raw Material', required=True, domain="[('state', '=', 'approve')]")
    product_uom_id = fields.Many2one('uom.uom', 'Unit of Measure', readonly=True, related='product_id.uom_id')    
    qty = fields.Float(default=1, string='Quantity', digits=(12, 6))
    
    @api.constrains('qty')
    def _check_negative_qty(self):
        for rec in self:
            if rec.qty <= 0:
                raise ValidationError("RM Quantity can not be 0 or negative!")
                
    @api.constrains('product_id')
    def _check_unique_constraint_product_id(self):        
        for rec in self:
            if rec.product_id.id == rec.head_id.product_id.id:
                raise ValidationError("Finish product and Raw Material can not be same!")
            else:                
                msg = 'Product "%s"' % rec.product_id.display_name
                envobj = self.env['single.line.mo2.std.rm.line']
                conditionlist = [('head_id', '=', rec.head_id.id), ('product_id', '=', rec.product_id.id)]
                validator.check_duplicate_value(rec, envobj, conditionlist, msg)
            
            


