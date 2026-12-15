from odoo import api, models
from odoo.exceptions import AccessError

from .create_so_territory_mixin import CreateSoTerritoryMixin


class ResPartner(CreateSoTerritoryMixin, models.Model):
    _inherit = 'res.partner'

    @api.model
    def create(self, vals):
        if hasattr(self, "_prepare_vals_sale_zone_from_thana"):
            vals = self._prepare_vals_sale_zone_from_thana(vals)
        if self._user_is_create_so_officer():
            territory_id = vals.get('sale_territory_id')
            parent_id = vals.get('parent_id')
            if territory_id:
                territory = self.env['sale.territory'].browse(territory_id)
                self._check_create_so_territory_assignment(territory)
            elif parent_id:
                parent = self.env['res.partner'].browse(parent_id)
                self._check_create_so_partner_access(parent)
            else:
                raise AccessError(
                    'Sales territory is required when creating a customer.'
                )
        return super(ResPartner, self).create(vals)

    def write(self, vals):
        if hasattr(self, "_prepare_vals_sale_zone_from_thana"):
            vals = self._prepare_vals_sale_zone_from_thana(vals)
        if self._user_is_create_so_officer():
            if 'sale_territory_id' in vals:
                territory = (
                    self.env['sale.territory'].browse(vals['sale_territory_id'])
                    if vals['sale_territory_id']
                    else False
                )
                self._check_create_so_territory_assignment(territory)
            self._check_create_so_partner_access(self)
        return super(ResPartner, self).write(vals)

    def unlink(self):
        if self._user_is_create_so_officer():
            self._check_create_so_partner_access(self)
        return super(ResPartner, self).unlink()
