from odoo import api, models, _


class InheritProductCategory(models.Model):
    _inherit = 'product.category'

    @api.model
    def _get_next_valid_code(self):
        existing_codes = set(self.search([]).mapped('code'))
        code = self.env['ir.sequence'].next_by_code('product.category.code')
        while code in existing_codes:
            code = self.env['ir.sequence'].next_by_code('product.category.code')
        return code

    @api.model
    def create(self, vals):
        if not vals.get('code'):
            vals['code'] = self._get_next_valid_code()

        return super(InheritProductCategory, self).create(vals)

    def action_generate_missing_codes(self):
        for category in self.filtered(lambda c: not c.code):
            category.code = self._get_next_valid_code()
