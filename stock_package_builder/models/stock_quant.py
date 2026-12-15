# -*- coding: utf-8 -*-
from odoo import api, models, _
from odoo.exceptions import UserError, ValidationError


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    @api.constrains('package_id', 'product_id')
    def _check_package_product_match(self):
        for quant in self:
            package = quant.package_id
            if package and package.product_id and quant.product_id != package.product_id:
                raise ValidationError(_(
                    'Product %(product)s cannot be placed in package %(package)s '
                    '(product %(expected)s only).'
                ) % {
                    'product': quant.product_id.display_name,
                    'package': package.display_name,
                    'expected': package.product_id.display_name,
                })

    def _check_package_product_assignment(self, package):
        if not package or not package.product_id:
            return
        for quant in self:
            if quant.product_id != package.product_id:
                raise UserError(_(
                    'Product %(product)s cannot be placed in package %(package)s '
                    '(product %(expected)s only).'
                ) % {
                    'product': quant.product_id.display_name,
                    'package': package.display_name,
                    'expected': package.product_id.display_name,
                })

    @api.model
    def create(self, vals):
        quants = super(StockQuant, self).create(vals)
        if vals.get('package_id'):
            package = self.env['stock.quant.package'].browse(vals['package_id'])
            quants._check_package_product_assignment(package)
        return quants

    def write(self, vals):
        if vals.get('package_id'):
            package = self.env['stock.quant.package'].browse(vals['package_id'])
            self._check_package_product_assignment(package)
        return super(StockQuant, self).write(vals)

    def action_remove_from_package(self):
        for quant in self:
            if quant.package_id:
                quant.package_id._remove_serial_quant(quant)
        return False
