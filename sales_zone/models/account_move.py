from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    country_id = fields.Many2one(
        "res.country",
        string="Country",
        related="partner_id.country_id",
        store=True,
        readonly=True,
    )
    division_id = fields.Many2one(
        "division",
        string="Division",
        related="partner_id.division_id",
        store=True,
        readonly=True,
    )
    district_id = fields.Many2one(
        "district",
        string="District",
        related="partner_id.district_id",
        store=True,
        readonly=True,
    )
    thana_id = fields.Many2one(
        "district.thana",
        string="Upazila/Thana",
        related="partner_id.thana_id",
        store=True,
        readonly=True,
    )
    sale_cluster_id = fields.Many2one(
        "sale.cluster",
        string="Cluster",
        related="partner_id.sale_cluster_id",
        store=True,
        readonly=True,
    )
    sale_division_id = fields.Many2one(
        "sale.division",
        string="Sales Division",
        related="partner_id.sale_division_id",
        store=True,
        readonly=True,
    )
    sale_region_id = fields.Many2one(
        "sale.region",
        string="Sales Region",
        related="partner_id.sale_region_id",
        store=True,
        readonly=True,
    )
    sale_area_id = fields.Many2one(
        "sale.area",
        string="Sales Area",
        related="partner_id.sale_area_id",
        store=True,
        readonly=True,
    )
    sale_territory_id = fields.Many2one(
        "sale.territory",
        string="Sales Territory",
        related="partner_id.sale_territory_id",
        store=True,
        readonly=True,
    )
    sale_market_id = fields.Many2one(
        "sale.market",
        string="Sales Market",
        related="partner_id.sale_market_id",
        store=True,
        readonly=True,
    )

