import logging

from odoo import fields, models, _
from odoo.exceptions import UserError
from odoo.tools import float_compare

_logger = logging.getLogger(__name__)


class InheritProductProduct(models.Model):
    _inherit = 'product.product'

    price_history_ids = fields.One2many('product.price.history', 'product_id', string='Price History')

    def _create_price_history(self, from_standard_price, to_standard_price, from_other_cost, to_other_cost):
        price_histroy = self.env['product.price.history'].create({
            'product_id': self.id,
            'date': fields.Datetime.now(),
            'from_standard_price': from_standard_price,
            'to_standard_price': to_standard_price,
            'from_other_cost': from_other_cost,
            'to_other_cost': to_other_cost,
            'responsible_user': self.env.user.id,
            'source': 'manual'
        })

        return price_histroy

    def _change_other_cost(self, new_price, counterpart_account_id=False):
        """Helper to create the stock valuation layers and the account moves
        after an update of other cost.

        :param new_price: new other cost
        """
        # COST_GAP_INSTRUMENT begin
        for product in self:
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={new_price=%s, counterpart_account_id=%s} | out={}',
                'before', 'manual_other_cost', product.display_name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date, new_price, counterpart_account_id,
            )
        # COST_GAP_INSTRUMENT end
        # Handle stock valuation layers.
        svl_vals_list = []
        company_id = self.env.company
        for product in self:
            if product.cost_method not in ('standard', 'average'):
                continue
            quantity_svl = product.sudo().quantity_svl
            if float_compare(quantity_svl, 0.0, precision_rounding=product.uom_id.rounding) <= 0:
                continue
            diff = new_price - product.other_cost
            value = company_id.currency_id.round(quantity_svl * diff)
            if company_id.currency_id.is_zero(value):
                continue

            svl_vals = {
                'company_id': company_id.id,
                'product_id': product.id,
                'description': _('Product other cost manually modified (from %s to %s)') % (product.other_cost, new_price),
                'value': value,
                'quantity': 0,
            }
            svl_vals_list.append(svl_vals)
        stock_valuation_layers = self.env['stock.valuation.layer'].sudo().create(svl_vals_list)

        # Handle account moves.
        product_accounts = {product.id: product.product_tmpl_id.get_product_accounts() for product in self}
        am_vals_list = []
        for stock_valuation_layer in stock_valuation_layers:
            product = stock_valuation_layer.product_id
            value = stock_valuation_layer.value

            if product.type != 'product' or product.valuation != 'real_time':
                continue

            # Sanity check.
            if counterpart_account_id is False:
                raise UserError(_('You must set a counterpart account.'))
            if not product_accounts[product.id].get('stock_valuation'):
                raise UserError(_('You don\'t have any stock valuation account defined on your product category. You must define one before processing this operation.'))

            if value < 0:
                debit_account_id = counterpart_account_id
                credit_account_id = product_accounts[product.id]['stock_valuation'].id
            else:
                debit_account_id = product_accounts[product.id]['stock_valuation'].id
                credit_account_id = counterpart_account_id

            move_vals = {
                'journal_id': product_accounts[product.id]['stock_journal'].id,
                'company_id': company_id.id,
                'ref': product.default_code,
                'stock_valuation_layer_ids': [(6, None, [stock_valuation_layer.id])],
                'line_ids': [(0, 0, {
                    'name': _('%s changed other cost from %s to %s - %s') % (self.env.user.name, product.other_cost, new_price, product.display_name),
                    'account_id': debit_account_id,
                    'debit': abs(value),
                    'credit': 0,
                    'product_id': product.id,
                }), (0, 0, {
                    'name': _('%s changed other cost from %s to %s - %s') % (self.env.user.name, product.other_cost, new_price, product.display_name),
                    'account_id': credit_account_id,
                    'debit': 0,
                    'credit': abs(value),
                    'product_id': product.id,
                })],
            }
            am_vals_list.append(move_vals)
        account_moves = self.env['account.move'].create(am_vals_list)
        if account_moves:
            account_moves.post()

        self._create_price_history(from_standard_price=self.standard_price, to_standard_price=self.standard_price, from_other_cost=self.other_cost,to_other_cost=new_price)

        # Actually update the standard price.
        self.with_context(force_company=company_id.id).sudo().write({'other_cost': new_price})

        stock_rows = self.env['stock.quant'].search([('product_id', '=', self.id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')])
        for row in stock_rows:
            # query = """ UPDATE stock_quant SET other_cost_rate = %s, total_cost_rate= %s WHERE id = %s and quantity > 0 """
            # self.env.cr.execute(query, [self.other_cost, self.other_cost * row.quantity, row.id])
            row._set_other_cost_on_stock_quant(self.other_cost)
        # COST_GAP_INSTRUMENT begin
        for product in self:
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={new_price=%s} | out={other=%s}',
                'after', 'manual_other_cost', product.display_name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date, new_price, product.other_cost,
            )
        # COST_GAP_INSTRUMENT end

    def _change_standard_price(self, new_price, counterpart_account_id=False):
        for product in self:
            try:
                # COST_GAP_INSTRUMENT begin
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={new_price=%s, counterpart_account_id=%s} | out={}',
                    'before', 'manual_standard_price', product.display_name,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date, new_price, counterpart_account_id,
                )
                # COST_GAP_INSTRUMENT end
                self._create_price_history(
                    from_standard_price=product.standard_price,
                    to_standard_price=new_price,
                    from_other_cost=product.other_cost,
                    to_other_cost=product.other_cost
                )
                res = super(InheritProductProduct, self)._change_standard_price(new_price, counterpart_account_id)
                # COST_GAP_INSTRUMENT begin
                _logger.info(
                    'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                    'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                    'in={new_price=%s} | out={std=%s, res=%s}',
                    'after', 'manual_standard_price', product.display_name,
                    product.display_name, product.default_code,
                    product.standard_price, product.other_cost, product.quantity_svl,
                    product.write_date, new_price, product.standard_price, res,
                )
                # COST_GAP_INSTRUMENT end
                return res
            except Exception as e:
                raise UserError(f"Failed to change the standard price: {e}")
