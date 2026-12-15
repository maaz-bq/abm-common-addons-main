from odoo import fields, models


class DistrictThana(models.Model):
    _name = "district.thana"
    _inherit = ["district.thana", "mail.thread", "mail.activity.mixin"]

    sale_territory_id = fields.Many2one("sale.territory", string="Sales Territory")
    sale_area_id = fields.Many2one(
        "sale.area",
        string="Sales Area",
        related="sale_territory_id.sale_area_id",
        store=True,
        readonly=True,
    )
    sale_region_id = fields.Many2one(
        "sale.region",
        string="Sales Region",
        related="sale_territory_id.sale_region_id",
        store=True,
        readonly=True,
    )
    sale_division_id = fields.Many2one(
        "sale.division",
        string="Sales Division",
        related="sale_territory_id.sale_division_id",
        store=True,
        readonly=True,
    )
    sale_cluster_id = fields.Many2one(
        "sale.cluster",
        string="Cluster",
        related="sale_territory_id.sale_cluster_id",
        store=True,
        readonly=True,
    )
    sale_market_ids = fields.One2many(
        "sale.market", "thana_id", string="Sales Markets", readonly=True,
    )
