from odoo import fields, models


class ServicePackage(models.Model):
    _name = "service.package"
    _description = "Service Package"

    name = fields.Many2one('product.product', string='Product', help='Select the Product')
    package_line = fields.One2many('service.package.line', 'package_id', string='Package Line', copy=True, auto_join=True)


class ServicePackageLine(models.Model):
    _name = "service.package.line"
    _description = "Service Package Line"

    package_id = fields.Many2one('service.package', string='Package Reference', ondelete='cascade', index=True, copy=False)
    name = fields.Many2one('product.product', string='Product')
    product_label = fields.Many2one('parts.label', string='Parts Label', help='Such as, PP')
    serial = fields.Integer(string='Service Serial', help='From 1 to 20. Please be careful about this. Putting wrong data will result wrong output!')
    quantity = fields.Integer(string='Quantity', default='1', help='Such as, 1')
