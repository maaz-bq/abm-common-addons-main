from odoo import api, fields, models
from odoo.addons.helper import validator


class InheritedMrpBomInheritCusMO(models.Model):
    _inherit = 'mrp.bom'
    _description = 'Bill of Material'

    location_id = fields.Many2one('stock.location', string='Location', domain="[('usage', '=', 'internal')]")
    product_tmpl_id = fields.Many2one(
        'product.template', 'Product',
        check_company=True, copy=False, required=False,
        domain="[('type', 'in', ['product', 'consu']), '|', ('company_id', '=', False), ('company_id', '=', company_id)]")

    def action_check_availability_location(self):
        return {
            'name': 'Bills of Materials Location',
            'view_mode': 'form',
            'res_model': 'mrp.bom.location.wizard',
            'view_type': 'form',
            'type': 'ir.actions.act_window',
            'target': 'new',
        }

    @api.constrains('product_tmpl_id')
    def _check_unique_constraint_problem_tmpl_id(self):
        for rec in self:
            msg = 'This BOM with this product "%s".' % rec.product_tmpl_id.display_name
            envobj = self.env['mrp.bom']
            conditionlist = [('product_tmpl_id', '=', rec.product_tmpl_id.id), ('active', '=', True)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)


class InheritedMrpBomLineInheritCusMO(models.Model):
    _inherit = 'mrp.bom.line'
    _description = 'Bill of Material Line'

    available_stock = fields.Float(string='On Hand Stock')
    act_available_stock = fields.Float(string='Available Stock')

    @api.constrains('product_id')
    def _check_unique_product_line(self):
        for rec in self:
            msg = '"%s" product line' % rec.product_id.name
            envobj = self.env['mrp.bom.line']
            conditionlist = [('bom_id', '=', rec.bom_id.id), ('product_id', '=', rec.product_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)
