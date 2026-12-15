# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _compute_tax_id(self):
        """Do not copy ``product.taxes_id`` onto the line.

        ``product.taxes_id`` is used for VAT API product master / SALESINFO
        ``VAT_RATE``; sale line ``tax_id`` is set manually by the user.
        """
        return

    @api.model
    def _prepare_add_missing_fields(self, values):
        """On create, do not infer ``tax_id`` from the product onchange."""
        res = super(SaleOrderLine, self)._prepare_add_missing_fields(values)
        if values.get('product_id') and 'tax_id' not in values:
            res.pop('tax_id', None)
        return res

    def write(self, values):
        preserve_taxes = 'product_id' in values and 'tax_id' not in values
        tax_by_line = {}
        if preserve_taxes:
            tax_by_line = {line.id: line.tax_id.ids for line in self}
        result = super(SaleOrderLine, self).write(values)
        if preserve_taxes:
            for line in self:
                line.tax_id = [(6, 0, tax_by_line.get(line.id, []))]
        return result

    @api.onchange('product_id')
    def product_id_change(self):
        """Run standard product onchange but keep line taxes user-controlled."""
        result = super(SaleOrderLine, self).product_id_change()
        self.tax_id = self.env['account.tax']
        return result
