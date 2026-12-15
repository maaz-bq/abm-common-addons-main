# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class StockGeneratePackageWizard(models.TransientModel):
    _name = 'stock.generate.package.wizard'
    _description = 'Generate empty packages'

    quantity = fields.Integer(
        string='Quantity',
        required=True,
        default=1,
    )
    location_id = fields.Many2one(
        'stock.location',
        string='Location',
        required=True,
        domain="[('usage', '=', 'internal')]",
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        domain="[('tracking', '=', 'serial')]",
    )

    @api.model
    def default_get(self, fields_list):
        res = super(StockGeneratePackageWizard, self).default_get(fields_list)
        user = self.env.user
        if 'location_id' in fields_list and not res.get('location_id'):
            work_location = getattr(user, 'work_location_id', False)
            if work_location and work_location.usage == 'internal':
                res['location_id'] = work_location.id
        return res

    @api.constrains('quantity')
    def _check_quantity(self):
        for wizard in self:
            if wizard.quantity < 1:
                raise ValidationError(_('Quantity must be at least 1.'))

    def action_generate(self):
        self.ensure_one()
        if not self.product_id:
            raise ValidationError(_('Product is required.'))
        vals_list = [
            {
                'build_location_id': self.location_id.id,
                'product_id': self.product_id.id,
            }
            for _ in range(self.quantity)
        ]
        packages = self.env['stock.quant.package'].create(vals_list)
        tree_view = self.env.ref(
            'stock_package_builder.view_quant_package_builder_tree'
        )
        form_view = self.env.ref(
            'stock_package_builder.view_quant_package_builder_form'
        )
        return {
            'type': 'ir.actions.act_window',
            'name': _('Generated Packages'),
            'res_model': 'stock.quant.package',
            'view_mode': 'tree,form',
            'views': [(tree_view.id, 'tree'), (form_view.id, 'form')],
            'domain': [('id', 'in', packages.ids)],
            'target': 'current',
        }
