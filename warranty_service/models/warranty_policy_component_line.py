# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class WarrantyPolicyComponentLine(models.Model):
    _name = 'warranty.policy.component.line'
    _description = 'Warranty Policy Component Line'
    _order = 'product_id'

    policy_id = fields.Many2one(
        'warranty.policy',
        string='Policy',
        required=True,
        ondelete='cascade',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Component',
        required=True,
        readonly=True,
    )
    qty = fields.Float(
        string='Quantity',
        digits=(12, 6),
        readonly=True,
    )
    rm_line_id = fields.Many2one(
        'single.line.mo2.std.rm.line',
        string='Conversion Standard Line',
        readonly=True,
        ondelete='set null',
    )
    same_as_product = fields.Boolean(
        string='Same as Product Warranty',
        default=True,
        help='When set, this component inherits the product warranty period from the policy.',
    )
    component_policy_id = fields.Many2one(
        'warranty.policy',
        string='Component Warranty Policy',
        domain="[('product_id', '=', product_id), ('id', '!=', policy_id)]",
        help='Separate warranty policy for this component when not using the product period.',
    )
    company_id = fields.Many2one(
        related='policy_id.company_id',
        store=True,
        readonly=True,
    )

    @api.constrains('same_as_product', 'component_policy_id', 'product_id')
    def _check_component_policy(self):
        for line in self:
            if line.same_as_product:
                continue
            if not line.component_policy_id:
                raise ValidationError(_(
                    'Component "%s" requires a separate warranty policy when '
                    '"Same as Product Warranty" is not ticked.'
                ) % line.product_id.display_name)
            if line.component_policy_id.product_id != line.product_id:
                raise ValidationError(_(
                    'The selected component warranty policy must be defined for '
                    'component "%s".'
                ) % line.product_id.display_name)
            if line.component_policy_id == line.policy_id:
                raise ValidationError(_(
                    'A component cannot reference the same warranty policy as its parent product.'
                ))

    @api.onchange('same_as_product')
    def _onchange_same_as_product(self):
        if self.same_as_product:
            self.component_policy_id = False
