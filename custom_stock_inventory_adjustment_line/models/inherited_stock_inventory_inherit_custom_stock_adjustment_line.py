from odoo import _, models, fields, api


class StockInventory(models.Model):
    _inherit = "stock.inventory"

    category_ids = fields.Many2many('product.category', string="Product Categories",
                                    states={'draft': [('readonly', False)]}, )
    reason = fields.Char(string="Reason")

    @api.onchange('category_ids')
    def _onchange_category_ids(self):
        if self.category_ids:
            category_ids = self.category_ids.ids
            product_ids = self.env['product.product'].search([('state', '=', 'approve'), ('categ_id', 'child_of', category_ids)])
            return {'domain': {'product_ids': [('id', 'in', product_ids.ids)]}, 'value': {'product_ids': product_ids.ids}}
        else:
            return {'domain': {'product_ids': []},
                    'value': {'product_ids': None}}

    def action_validated_inventory_lines(self):
        self.ensure_one()
        action = {
            "type": "ir.actions.act_window",
            "views": [
                (
                    self.env.ref(
                        "custom_stock_inventory_adjustment_line.stock_inventory_line_tree_readonly"
                    ).id,
                    "tree",
                )
            ],
            "view_mode": "tree",
            "name": _("Inventory Lines"),
            "res_model": "stock.inventory.line",
        }
        domain = [
            ("inventory_id", "=", self.id),
            ("location_id.usage", "in", ["internal", "transit"]),
        ]
        action["domain"] = domain
        return action

    def action_validate(self):
        res = super(StockInventory, self).action_validate()

        #------backdate update
        common_rows = self.env['custom.common.settings'].search([('key', '=', 'inventory_backdate_allowed'), ('value', '=', True)], limit=1)
        if common_rows:
            move_obj = self.env['stock.move'].search([('inventory_id', '=', self.id)])
            for rec in move_obj:
                accounting_date = self.accounting_date
                rec.date = accounting_date
                move_line_obj = self.env['stock.move.line'].search([('move_id', '=', rec.id)])
                for m in move_line_obj:
                    m.date = accounting_date
        return res