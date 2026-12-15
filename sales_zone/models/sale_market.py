from odoo import api, fields, models
from odoo.addons.helper import validator


class SaleMarket(models.Model):
    _name = "sale.market"
    _description = "Sales Market"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name asc"

    name = fields.Char(string="Name", required=True, size=100, tracking=True,
                       help="Name can be maximum 100 characters")
    thana_id = fields.Many2one("district.thana", string="Upazila/Thana", required=True, tracking=True)
    sale_territory_id = fields.Many2one("sale.territory", string="Sales Territory", tracking=True)
    sale_area_id = fields.Many2one("sale.area", string="Sales Area", tracking=True)
    sale_region_id = fields.Many2one("sale.region", string="Sales Region", tracking=True)
    sale_division_id = fields.Many2one("sale.division", string="Sales Division", tracking=True)
    sale_cluster_id = fields.Many2one("sale.cluster", string="Cluster", tracking=True)
    country_id = fields.Many2one("res.country", string="Country", tracking=True)

    @api.onchange("country_id")
    def _onchange_country(self):
        self.sale_cluster_id = False
        self.sale_division_id = False
        self.sale_region_id = False
        self.sale_area_id = False
        self.sale_territory_id = False
        self.thana_id = False

    @api.onchange("sale_cluster_id")
    def _onchange_cluster(self):
        self.sale_division_id = False
        self.sale_region_id = False
        self.sale_area_id = False
        self.sale_territory_id = False
        self.thana_id = False

    @api.onchange("sale_division_id")
    def _onchange_division(self):
        self.sale_region_id = False
        self.sale_area_id = False
        self.sale_territory_id = False
        self.thana_id = False

    @api.onchange("sale_region_id")
    def _onchange_region(self):
        self.sale_area_id = False
        self.sale_territory_id = False
        self.thana_id = False

    @api.onchange("sale_area_id")
    def _onchange_area(self):
        self.sale_territory_id = False
        self.thana_id = False

    @api.onchange("sale_territory_id")
    def _onchange_territory(self):
        self.thana_id = False

    @api.onchange("thana_id")
    def _onchange_thana(self):
        self.name = False

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    @api.constrains("name")
    def _check_unique_constraint(self):
        msg = "Sales Market Name of the Upazila/Thana"
        envObj = self.env["sale.market"]
        conditionList = [
            ("country_id", "=", self.country_id.id),
            ("sale_cluster_id", "=", self.sale_cluster_id.id),
            ("sale_division_id", "=", self.sale_division_id.id),
            ("sale_region_id", "=", self.sale_region_id.id),
            ("sale_area_id", "=", self.sale_area_id.id),
            ("sale_territory_id", "=", self.sale_territory_id.id),
            ("thana_id", "=", self.thana_id.id),
            ("name", "=ilike", self.name),
        ]
        validator.check_duplicate_value(self, envObj, conditionList, msg)
