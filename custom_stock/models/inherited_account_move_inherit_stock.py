from odoo import models, _, fields, api


class InheritedAccountMoveLineInheritStock(models.Model):
    _inherit = "account.move.line"
    _description = "Account Move Line Inherit"

    location_id = fields.Many2one('stock.location', string='Location',
                                  domain="[('state', '=', 'done')]")

    @api.model_create_multi
    def create(self, vals_list):
        seen_stock_move = set()

        for vals in vals_list:
            account_move = self.env['account.move'].search([('id', '=', vals['move_id'])])
            
            # internal transfer or inventory adjustment
            if account_move.picking_id.picking_type_id.code == 'internal' or (account_move.ref and account_move.ref.startswith('INV:')):
                
                product_id = vals.get('product_id')
                quantity = vals.get('quantity')
                
                # inventory adjustment and internal transfer to project location	
                # the move_id in this case does not have any picking_id	
                # but product_id and quantity are available	
                # {	
                #     'name': 'WH/INT/00621 - Something 10 Inch Black Wire', 	
                #     'product_id': 1280, 	
                #     'quantity': -1.0, 	
                #     'product_uom_id': 1, 	
                #     'ref': 'WH/INT/00621 - Something 10 Inch Black Wire',	
                #     'partner_id': False, 	
                #     'credit': 11700.0, 	
                #     'debit': 0, 	
                #     'account_id': 4978, 	
                #     'move_id': 9999, 	
                #     'company_currency_id': 55	
                # }
                if product_id and quantity:
                    product = self.env['product.product'].browse(vals['product_id'])
                    total_other_cost = product.other_cost * abs(vals['quantity'])

                    if product.other_cost:
                        if vals['debit']:
                            vals['debit'] += total_other_cost
                        else:
                            vals['credit'] += total_other_cost

                # internal transfer to factory type location	
                # the move_id in this case have picking_id	
                # but no product_id or quantity are available	
                # {	
                #     'name': 'WH/INT/00623', 	
                #     'account_id': 4978, 	
                #     'credit': 0.0, 	
                #     'debit': 11700.0,	
                #     'partner_id': False, 	
                #     'move_id': 10001, 	
                #     'company_currency_id': 55	
                # }
                elif account_move.picking_id.picking_type_id.code == 'internal':
                    for stock_move in account_move.picking_id.move_lines:
                        if stock_move.other_cost and (stock_move.other_cost, True if vals['debit'] else False) not in seen_stock_move:
                            if vals['debit']:
                                vals['debit'] += stock_move.other_cost * stock_move.product_uom_qty
                            else:
                                vals['credit'] += stock_move.other_cost * stock_move.product_uom_qty
                            seen_stock_move.add((stock_move.other_cost * stock_move.product_uom_qty, True if vals['debit'] else False))

        res = super(InheritedAccountMoveLineInheritStock, self).create(vals_list)
        return res