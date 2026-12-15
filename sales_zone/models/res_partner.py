from odoo import api, fields, models

SKIP_THANA_ZONE_SYNC = "sales_zone_skip_thana_zone_sync"


class ResPartner(models.Model):
    _inherit = "res.partner"

    sale_cluster_id = fields.Many2one("sale.cluster", string="Cluster")
    sale_division_id = fields.Many2one("sale.division", string="Sales Division")
    sale_region_id = fields.Many2one("sale.region", string="Sales Region")
    sale_area_id = fields.Many2one("sale.area", string="Sales Area")
    sale_territory_id = fields.Many2one("sale.territory", string="Sales Territory")
    sale_market_id = fields.Many2one("sale.market", string="Sales Market")

    def _sale_zone_vals_from_thana(self, thana):
        if not thana:
            return {}
        territory = thana.sale_territory_id
        if not territory:
            return {}
        vals = {
            "sale_territory_id": territory.id,
            "sale_area_id": territory.sale_area_id.id or False,
            "sale_region_id": territory.sale_region_id.id or False,
            "sale_division_id": territory.sale_division_id.id or False,
            "sale_cluster_id": territory.sale_cluster_id.id or False,
            "sale_market_id": False,
        }
        if territory.country_id:
            vals["country_id"] = territory.country_id.id
        return vals

    @api.model
    def _prepare_vals_sale_zone_from_thana(self, vals):
        if self.env.context.get(SKIP_THANA_ZONE_SYNC):
            return vals
        if "thana_id" not in self._fields or "thana_id" not in vals:
            return vals
        thana = (
            self.env["district.thana"].browse(vals["thana_id"])
            if vals.get("thana_id")
            else self.env["district.thana"]
        )
        zone_vals = self._sale_zone_vals_from_thana(thana)
        if not zone_vals:
            return vals
        merged = dict(vals)
        merged.update(zone_vals)
        return merged

    @api.model
    def create(self, vals):
        vals = self._prepare_vals_sale_zone_from_thana(vals)
        return super(ResPartner, self).create(vals)

    def write(self, vals):
        if not self.env.context.get(SKIP_THANA_ZONE_SYNC):
            vals = self._prepare_vals_sale_zone_from_thana(vals)
        return super(ResPartner, self).write(vals)

    @api.onchange("thana_id")
    def _onchange_thana_id_sale_zone(self):
        if "thana_id" not in self._fields:
            return
        zone_vals = self._sale_zone_vals_from_thana(self.thana_id)
        for field, value in zone_vals.items():
            if field in self._fields:
                setattr(self, field, value)

    @api.onchange("sale_cluster_id")
    def _onchange_sale_cluster(self):
        self.sale_division_id = False
        self.sale_region_id = False
        self.sale_area_id = False
        self.sale_territory_id = False
        self.sale_market_id = False

    @api.onchange("sale_division_id")
    def _onchange_sale_division(self):
        self.sale_region_id = False
        self.sale_area_id = False
        self.sale_territory_id = False
        self.sale_market_id = False

    @api.onchange("sale_region_id")
    def _onchange_sale_region(self):
        self.sale_area_id = False
        self.sale_territory_id = False
        self.sale_market_id = False

    @api.onchange("sale_area_id")
    def _onchange_sale_area(self):
        self.sale_territory_id = False
        self.sale_market_id = False

    @api.onchange("sale_territory_id")
    def _onchange_sale_territory(self):
        self.sale_market_id = False
