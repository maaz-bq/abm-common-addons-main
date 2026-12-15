from odoo import api, fields, models, _


class InheritMRPProduction(models.Model):
    _inherit = 'mrp.production'

    def _prepare_stock_lot_values(self):
        self.ensure_one()
        if self.product_id.tracking == 'lot':
            if self.product_id.lot_sequence_id:
                name = self.product_id.lot_sequence_id._next()
            else:
                name = self.env['ir.sequence'].next_by_code('stock.lot.serial')
            exist_lot = self.env['stock.lot'].search([
                ('product_id', '=', self.product_id.id),
                ('company_id', '=', self.company_id.id),
                ('name', '=', name),
            ], limit=1)
            if exist_lot:
                name = self.env['stock.lot']._get_next_serial(self.company_id, self.product_id)
        else:
            name = self.env['stock.lot']._get_next_serial(self.company_id, self.product_id) or self.env[
                'ir.sequence'].next_by_code('stock.lot.serial')
        return {
            'product_id': self.product_id.id,
            'company_id': self.company_id.id,
            'name': name,
        }
