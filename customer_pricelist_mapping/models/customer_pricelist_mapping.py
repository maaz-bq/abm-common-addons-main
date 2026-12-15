import logging

from odoo import api, fields, models, _, exceptions

_logger = logging.getLogger(__name__)


class CustomerPricelistMapping(models.Model):
    _name = 'customer.pricelist.mapping'
    _description = 'Customer Pricelist Mapping'

    name = fields.Char(string='Customer Pricelist Mapping')
    mapping_line = fields.One2many('customer.pricelist.mapping.line', 'mapping_id', string='Mapping Lines', copy=True,
                                   auto_join=True)
    description = fields.Text(string='Description')


class CustomerPricelistMappingLline(models.Model):
    _name = 'customer.pricelist.mapping.line'
    _description = 'Customer Pricelist Mapping Line'

    mapping_id = fields.Many2one('customer.pricelist.mapping', string='Mapping Reference', required=True,
                                 ondelete='cascade', index=True, copy=False)
    name = fields.Char(string='Description')
    customer_type = fields.Many2one('customer.type', string='Customer Type', help='Customer Type')
    pricelist = fields.Many2one('product.pricelist', string='Pricelist', help='Select Pricelist')

    @api.model
    def create(self, vals):
        mapping = self.search([('customer_type', '=', vals['customer_type'])])

        if mapping:
            raise exceptions.ValidationError(_('Pricelist for the Customer Type already set!!!'))
        else:
            res = super(CustomerPricelistMappingLline, self).create(vals)

            return res

    def write(self, vals):

        if 'customer_type' in vals:
            mapping = self.search([('customer_type', '=', vals['customer_type'])])
            if mapping:
                raise exceptions.ValidationError(_('Pricelist for the Customer Type already set!!!'))

            else:
                res = super(CustomerPricelistMappingLline, self).write(vals)

                return res
        else:
            res = super(CustomerPricelistMappingLline, self).write(vals)

            return res
