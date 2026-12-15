from odoo import api, fields, models
from odoo.addons.helper import validator


class SaleCluster(models.Model):
    _name = "sale.cluster"
    _description = "Sales Cluster"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name asc"

    name = fields.Char(string="Name", required=True, size=100, tracking=True,
                       help="Name can be maximum 100 characters")
    country_id = fields.Many2one("res.country", string="Country", required=True, tracking=True)

    sale_division_ids = fields.One2many("sale.division", "sale_cluster_id",
                                        string="Sales Divisions", readonly=True)
    sale_region_ids = fields.One2many("sale.region", "sale_cluster_id",
                                      string="Sales Regions", readonly=True)
    sale_area_ids = fields.One2many("sale.area", "sale_cluster_id",
                                    string="Sales Areas", readonly=True)
    sale_territory_ids = fields.One2many("sale.territory", "sale_cluster_id",
                                         string="Sales Territories", readonly=True)
    thana_ids = fields.One2many("district.thana", "sale_cluster_id",
                                string="Upazila/Thana", readonly=True)
    sale_market_ids = fields.One2many("sale.market", "sale_cluster_id",
                                      string="Sales Markets", readonly=True)

    @api.onchange("country_id")
    def _onchange_country(self):
        self.name = False

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    @api.constrains("name")
    def _check_unique_constraint(self):
        msg = "Cluster Name of the country"
        envObj = self.env["sale.cluster"]
        conditionList = [
            ("country_id", "=", self.country_id.id),
            ("name", "=ilike", self.name),
        ]
        validator.check_duplicate_value(self, envObj, conditionList, msg)
