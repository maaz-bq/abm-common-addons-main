from odoo import _, api, fields, models


# Maps a zone-model _name to the field name on sales.zone.target.line that
# links the line to that ancestor (or the leaf itself).
_ZONE_LINE_FIELD = {
    "sale.territory": "leaf_zone_id",
    "sale.area":      "sale_area_id",
    "sale.region":    "sale_region_id",
    "sale.division":  "sale_division_id",
    "sale.cluster":   "sale_cluster_id",
}


class SalesZoneTargetZoneMixin(models.AbstractModel):
    """Reusable mixin applied to every parent zone model so a manager can
    see the rolled-up Sales / Collection target and achievement for the
    active period straight from the zone's form view.

    The mixin reads the underlying ``sales.zone.target.line`` rows and
    aggregates them on demand; nothing is stored separately.

    Concrete zone models inherit it as the second name in their
    ``_inherit`` list (same pattern used by ``sales.designation``)::

        class SaleArea(models.Model):
            _name = "sale.area"
            _inherit = ["sale.area", "sales.zone.target.zone.mixin"]
    """

    _name = "sales.zone.target.zone.mixin"
    _description = "Sales Zone Target Display Mixin"

    company_currency_id = fields.Many2one(
        "res.currency",
        string="Display Currency",
        compute="_compute_company_currency",
    )

    active_sales_target_id = fields.Many2one(
        "sales.zone.target",
        string="Active Sales Target",
        compute="_compute_active_targets",
    )
    active_collection_target_id = fields.Many2one(
        "sales.zone.target",
        string="Active Collection Target",
        compute="_compute_active_targets",
    )

    sales_target_amount = fields.Monetary(
        string="Sales Target",
        compute="_compute_zone_target_amounts",
        currency_field="company_currency_id",
    )
    sales_achievement_amount = fields.Monetary(
        string="Sales Achievement",
        compute="_compute_zone_target_amounts",
        currency_field="company_currency_id",
    )
    sales_variance = fields.Monetary(
        string="Sales Variance",
        compute="_compute_zone_target_amounts",
        currency_field="company_currency_id",
    )

    collection_target_amount = fields.Monetary(
        string="Collection Target",
        compute="_compute_zone_target_amounts",
        currency_field="company_currency_id",
    )
    collection_achievement_amount = fields.Monetary(
        string="Collection Achievement",
        compute="_compute_zone_target_amounts",
        currency_field="company_currency_id",
    )
    collection_variance = fields.Monetary(
        string="Collection Variance",
        compute="_compute_zone_target_amounts",
        currency_field="company_currency_id",
    )

    zone_target_line_count = fields.Integer(
        string="Target Line Count",
        compute="_compute_zone_target_amounts",
    )
    # Host fields for progressbar widgets only (never repeat achievement
    # monetary fields in the same view or Odoo merges widget types).
    sales_achievement_progressbar_value = fields.Float(
        string="Sales Progress",
        compute="_compute_zone_target_amounts",
        digits=(16, 2),
    )
    collection_achievement_progressbar_value = fields.Float(
        string="Collection Progress",
        compute="_compute_zone_target_amounts",
        digits=(16, 2),
    )

    # ----- computes --------------------------------------------------------

    def _compute_company_currency(self):
        currency = self.env.company.currency_id
        for rec in self:
            rec.company_currency_id = currency

    def _compute_active_targets(self):
        """Find the currently-active target of each type whose period
        contains today. If multiple match (shouldn't, given the overlap
        guard), pick the most recently started one.
        """
        today = fields.Date.context_today(self)
        Target = self.env["sales.zone.target"].sudo()
        sales_t = Target.search([
            ("state", "=", "active"),
            ("target_type", "=", "sales"),
            ("date_start", "<=", today),
            ("date_end", ">=", today),
        ], order="date_start desc, id desc", limit=1)
        coll_t = Target.search([
            ("state", "=", "active"),
            ("target_type", "=", "collection"),
            ("date_start", "<=", today),
            ("date_end", ">=", today),
        ], order="date_start desc, id desc", limit=1)
        for rec in self:
            rec.active_sales_target_id = sales_t
            rec.active_collection_target_id = coll_t

    @api.depends(
        "active_sales_target_id",
        "active_collection_target_id",
    )
    def _compute_zone_target_amounts(self):
        Line = self.env["sales.zone.target.line"].sudo()
        field_name = _ZONE_LINE_FIELD.get(self._name)
        for rec in self:
            sales_target = 0.0
            sales_ach = 0.0
            coll_target = 0.0
            coll_ach = 0.0
            line_count = 0

            if field_name and rec.id:
                if rec.active_sales_target_id:
                    sales_lines = Line.search([
                        ("target_id", "=", rec.active_sales_target_id.id),
                        (field_name, "=", rec.id),
                    ])
                    sales_target = sum(sales_lines.mapped("target_amount"))
                    sales_ach = sum(sales_lines.mapped("achievement_amount"))
                    line_count += len(sales_lines)

                if rec.active_collection_target_id:
                    coll_lines = Line.search([
                        ("target_id", "=", rec.active_collection_target_id.id),
                        (field_name, "=", rec.id),
                    ])
                    coll_target = sum(coll_lines.mapped("target_amount"))
                    coll_ach = sum(coll_lines.mapped("achievement_amount"))
                    line_count += len(coll_lines)

            rec.sales_target_amount = sales_target
            rec.sales_achievement_amount = sales_ach
            rec.sales_variance = sales_target - sales_ach
            rec.collection_target_amount = coll_target
            rec.collection_achievement_amount = coll_ach
            rec.collection_variance = coll_target - coll_ach
            rec.zone_target_line_count = line_count
            rec.sales_achievement_progressbar_value = float(sales_ach or 0.0)
            rec.collection_achievement_progressbar_value = float(coll_ach or 0.0)

    # ----- smart button ----------------------------------------------------

    def action_open_target_lines(self):
        """Open every sales.zone.target.line that rolls up to this zone
        for the currently-active sales / collection targets."""
        self.ensure_one()
        field_name = _ZONE_LINE_FIELD.get(self._name)
        if not field_name:
            return False
        target_ids = []
        if self.active_sales_target_id:
            target_ids.append(self.active_sales_target_id.id)
        if self.active_collection_target_id:
            target_ids.append(self.active_collection_target_id.id)
        domain = [(field_name, "=", self.id)]
        if target_ids:
            domain.append(("target_id", "in", target_ids))
        return {
            "name": _("Target Lines under %s") % self.display_name,
            "type": "ir.actions.act_window",
            "res_model": "sales.zone.target.line",
            "view_mode": "tree,form,pivot,graph",
            "domain": domain,
        }
