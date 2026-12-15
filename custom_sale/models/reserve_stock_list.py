from odoo import fields, models, api, tools


class ReserveStockList(models.Model):
    """ List View of Reserve Stock """
    _name = 'reserve.stock.list'
    _description = 'Reserve Stock List'
    _auto = False

    product_id = fields.Many2one('product.product', string="Product", required=True)
    location_id = fields.Many2one('stock.location', string="Location", required=True)
    order_id = fields.Many2one('sale.order', string="Order", required=True)
    on_hand_stock = fields.Float(string='On Hand Qty.')
    reserve_stock = fields.Float(string='Reserve Qty.')
    salesperson_id = fields.Many2one('res.users', string='Reserved by', related='order_id.user_id')

    def name_get(self):
        res = []
        for field in self:
            res.append((field.id, '%s: %s - %s' % (field.location_id.name, field.order_id.name, field.product_id.name)))
        return res

    def init(self):
        tools.drop_view_if_exists(self._cr, 'reserve_stock_list')
        self._cr.execute("""
            CREATE OR REPLACE VIEW reserve_stock_list AS (
                SELECT
                    row_number() OVER () as id,
                    location_id, product_id, order_id, COALESCE(SUM(on_hand_stock), 0) AS on_hand_stock, COALESCE(SUM(reserve_stock), 0) AS reserve_stock
                FROM(
                    SELECT tbl1.location_id, tbl1.product_id, tbl2.order_id, COALESCE(SUM(tbl1.on_hand_stock), 0) AS on_hand_stock, COALESCE(SUM(tbl2.reserve_stock), 0) AS reserve_stock
                    FROM (
                        SELECT
                            stq.location_id, stq.product_id, COALESCE(SUM(stq.quantity), 0) AS on_hand_stock
                        FROM
                            stock_quant stq
                        LEFT JOIN
                            stock_location stl ON stl.id = stq.location_id
                        WHERE
                            stl.usage = 'internal' AND stl.state='done'
                        GROUP BY
                            stq.location_id, stq.product_id
                    ) tbl1
                    LEFT JOIN (
                        SELECT so.shop_id AS location_id, so.id AS order_id,
                            sol.product_id AS product_id,
                            COALESCE(SUM(sol.order_reserve_stock), 0) AS reserve_stock
                        FROM
                            sale_order AS so
                        JOIN
                            sale_order_line AS sol ON sol.order_id = so.id   
                        GROUP BY so.shop_id, sol.product_id, so.id
                    ) tbl2 ON (tbl2.product_id = tbl1.product_id AND tbl2.location_id = tbl1.location_id)
                    WHERE tbl2.reserve_stock > 0
                    GROUP BY tbl1.location_id, tbl1.product_id, tbl2.order_id
                ) AS main_tbl
                GROUP BY location_id, product_id, order_id
                ORDER BY location_id, product_id
            )
        """)

    @api.model
    def action_generate_reserve_stock_list_report(self):
        """ Action Method """
        tools.drop_view_if_exists(self._cr, 'reserve_stock_list')
        self._cr.execute("""
            CREATE OR REPLACE VIEW reserve_stock_list AS (
                SELECT
                    row_number() OVER () as id,
                    location_id, product_id, order_id, COALESCE(SUM(on_hand_stock), 0) AS on_hand_stock, COALESCE(SUM(reserve_stock), 0) AS reserve_stock
                FROM(
                    SELECT tbl1.location_id, tbl1.product_id, tbl2.order_id, COALESCE(SUM(tbl1.on_hand_stock), 0) AS on_hand_stock, COALESCE(SUM(tbl2.reserve_stock), 0) AS reserve_stock
                    FROM (
                        SELECT
                            stq.location_id, stq.product_id, COALESCE(SUM(stq.quantity), 0) AS on_hand_stock
                        FROM
                            stock_quant stq
                        LEFT JOIN
                            stock_location stl ON stl.id = stq.location_id
                        WHERE
                            stl.usage = 'internal' AND stl.state='done'
                        GROUP BY
                            stq.location_id, stq.product_id
                    ) tbl1
                    LEFT JOIN (
                        SELECT so.shop_id AS location_id, so.id AS order_id,
                            sol.product_id AS product_id,
                            COALESCE(SUM(sol.order_reserve_stock), 0) AS reserve_stock
                        FROM
                            sale_order AS so
                        JOIN
                            sale_order_line AS sol ON sol.order_id = so.id   
                        GROUP BY so.shop_id, sol.product_id, so.id
                    ) tbl2 ON (tbl2.product_id = tbl1.product_id AND tbl2.location_id = tbl1.location_id)
                    WHERE tbl2.reserve_stock > 0
                    GROUP BY tbl1.location_id, tbl1.product_id, tbl2.order_id
                ) AS main_tbl
                GROUP BY location_id, product_id, order_id
                ORDER BY location_id, product_id
            )
        """)

        IrModelData = self.env['ir.model.data']
        tree_view_id = IrModelData.xmlid_to_res_id('custom_sale.view_reserve_stock_list_tree')
        form_view_id = IrModelData.xmlid_to_res_id('custom_sale.view_reserve_stock_list_form')
        actionObject = IrModelData.xmlid_to_object('custom_sale.action_reserve_stock_list')

        action = actionObject.read(
            ['name', 'help', 'res_model', 'target', 'domain', 'context', 'search_view_id'])
        if not action:
            action = {}
        else:
            action = action[0]
        return {
            'type': 'ir.actions.act_window',
            'name': 'Reserve Stock List',
            'view_mode': 'tree, form',
            'res_model': 'reserve.stock.list',
            'views': [(tree_view_id, 'tree'), (form_view_id, 'form')],
            'context': {'search_default_group_by_product_id': 1, 'search_default_group_by_location_id': 1},
            'target': 'current'
        }
