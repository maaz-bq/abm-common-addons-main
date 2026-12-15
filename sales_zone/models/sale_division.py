from odoo import api, fields, models
from odoo.addons.helper import validator


class SaleDivision(models.Model):
    _name = "sale.division"
    _description = "Sales Division"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name asc"

    name = fields.Char(string="Name", required=True, size=100, tracking=True,
                       help="Name can be maximum 100 characters")
    sale_cluster_id = fields.Many2one("sale.cluster", string="Cluster", required=True, tracking=True)
    country_id = fields.Many2one("res.country", string="Country", required=True, tracking=True)

    sale_region_ids = fields.One2many("sale.region", "sale_division_id",
                                      string="Sales Regions", readonly=True)
    sale_area_ids = fields.One2many("sale.area", "sale_division_id",
                                    string="Sales Areas", readonly=True)
    sale_territory_ids = fields.One2many("sale.territory", "sale_division_id",
                                         string="Sales Territories", readonly=True)
    thana_ids = fields.One2many("district.thana", "sale_division_id",
                                string="Upazila/Thana", readonly=True)
    sale_market_ids = fields.One2many("sale.market", "sale_division_id",
                                      string="Sales Markets", readonly=True)

    @api.onchange("country_id")
    def _onchange_country(self):
        self.sale_cluster_id = False

    @api.onchange("sale_cluster_id")
    def _onchange_cluster(self):
        self.name = False

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    @api.constrains("name")
    def _check_unique_constraint(self):
        msg = "Sales Division Name of the cluster"
        envObj = self.env["sale.division"]
        conditionList = [
            ("country_id", "=", self.country_id.id),
            ("sale_cluster_id", "=", self.sale_cluster_id.id),
            ("name", "=ilike", self.name),
        ]
        validator.check_duplicate_value(self, envObj, conditionList, msg)
