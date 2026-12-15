from odoo import api, fields, models
from odoo.addons.helper import validator


class SaleArea(models.Model):
    _name = "sale.area"
    _description = "Sales Area"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name asc"

    name = fields.Char(string="Name", required=True, size=100, tracking=True,
                       help="Name can be maximum 100 characters")
    sale_region_id = fields.Many2one("sale.region", string="Sales Region", required=True, tracking=True)
    sale_division_id = fields.Many2one("sale.division", string="Sales Division", tracking=True)
    sale_cluster_id = fields.Many2one("sale.cluster", string="Cluster", tracking=True)
    country_id = fields.Many2one("res.country", string="Country", tracking=True)

    sale_territory_ids = fields.One2many("sale.territory", "sale_area_id",
                                         string="Sales Territories", readonly=True)
    thana_ids = fields.One2many("district.thana", "sale_area_id",
                                string="Upazila/Thana", readonly=True)
    sale_market_ids = fields.One2many("sale.market", "sale_area_id",
                                      string="Sales Markets", readonly=True)

    @api.onchange("country_id")
    def _onchange_country(self):
        self.sale_cluster_id = False
        self.sale_division_id = False
        self.sale_region_id = False

    @api.onchange("sale_cluster_id")
    def _onchange_cluster(self):
        self.sale_division_id = False
        self.sale_region_id = False

    @api.onchange("sale_division_id")
    def _onchange_division(self):
        self.sale_region_id = False

    @api.onchange("sale_region_id")
    def _onchange_region(self):
        self.name = False

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    @api.constrains("name")
    def _check_unique_constraint(self):
        msg = "Sales Area Name of the region"
        envObj = self.env["sale.area"]
        conditionList = [
            ("country_id", "=", self.country_id.id),
            ("sale_cluster_id", "=", self.sale_cluster_id.id),
            ("sale_division_id", "=", self.sale_division_id.id),
            ("sale_region_id", "=", self.sale_region_id.id),
            ("name", "=ilike", self.name),
        ]
        validator.check_duplicate_value(self, envObj, conditionList, msg)
