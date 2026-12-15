# -*- coding: utf-8 -*-
from odoo import models, _
from odoo.exceptions import UserError

_FLAGSHIP_BARCODE_MUTATION_FIELDS = frozenset({
    'qty_done', 'product_uom_qty', 'location_id', 'location_dest_id',
    'lot_id', 'lot_name', 'package_id', 'result_package_id',
})


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _flagship_line_operator(self):
        self.ensure_one()
        picking = self.picking_id
        user = self.env.user
        return (
            picking
            and user.has_group('bq_flagship.group_flagship_user')
            and not user.has_group('stock.group_stock_user')
            and picking.flagship_shop_id
            and user in picking.flagship_shop_id.user_ids
        )

    def _flagship_assert_barcode_mutation_allowed(self, vals=None):
        """Block scan-line changes on validated flagship sale deliveries."""
        if vals is not None and not (_FLAGSHIP_BARCODE_MUTATION_FIELDS & set(vals)):
            return
        blocked = self.filtered(
            lambda ml: (
                ml._flagship_line_operator()
                and ml.picking_id.flagship_role == 'sale'
                and ml.picking_id.state in ('done', 'cancel')
            )
        )
        if blocked:
            raise UserError(_(
                'This delivery is already validated. Close the barcode screen.'
            ))

    def write(self, vals):
        self._flagship_assert_barcode_mutation_allowed(vals)
        if set(vals) & {'qty_done', 'product_uom_qty', 'location_id', 'location_dest_id'}:
            operator = self.filtered(lambda ml: ml._flagship_line_operator())
            other = self - operator
            res = True
            if other:
                res = super(StockMoveLine, other).write(vals)
            if operator:
                res = super(StockMoveLine, operator.sudo()).write(vals) and res
            return res
        return super(StockMoveLine, self).write(vals)

    def unlink(self):
        self._flagship_assert_barcode_mutation_allowed()
        return super(StockMoveLine, self).unlink()