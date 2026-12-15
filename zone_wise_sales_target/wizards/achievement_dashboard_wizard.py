from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


TARGET_TYPE_SELECTION = [
    ("sales", "Sales"),
    ("collection", "Collection"),
]

GRANULARITY_SELECTION = [
    ("day", "Day"),
    ("week", "Week"),
    ("month", "Month"),
    ("year", "Year"),
]

ZONE_LEVEL_SELECTION = [
    ("territory", "Sales Territory"),
    ("area",      "Sales Area"),
    ("region",    "Sales Region"),
    ("division",  "Sales Division"),
    ("cluster",   "Cluster"),
]

# Maps zone_level on the wizard to the actual partner column used for grouping
# achievement, and the comodel of the zone records.
_ZONE_LEVEL_MAP = {
    "territory": ("sale_territory_id", "sale.territory"),
    "area":      ("sale_area_id",      "sale.area"),
    "region":    ("sale_region_id",    "sale.region"),
    "division":  ("sale_division_id",  "sale.division"),
    "cluster":   ("sale_cluster_id",   "sale.cluster"),
}


class AchievementDashboardWizard(models.TransientModel):
    _name = "sales.zone.achievement.dashboard.wizard"
    _description = "Sales Zone Achievement Dashboard Wizard"

    target_id = fields.Many2one(
        "sales.zone.target",
        string="Source Target",
        help="Optional: when set, fills the date range and target type "
             "from the chosen target record.",
    )
    target_type = fields.Selection(
        TARGET_TYPE_SELECTION, string="Target Type", default="sales", required=True,
    )
    date_from = fields.Date(string="From", required=True)
    date_to = fields.Date(string="To", required=True,
                          default=fields.Date.context_today)
    granularity = fields.Selection(
        GRANULARITY_SELECTION, string="Granularity",
        default="month", required=True,
    )
    zone_level = fields.Selection(
        ZONE_LEVEL_SELECTION, string="Zone Level",
        default="territory", required=True,
    )
    territory_ids = fields.Many2many(
        "sale.territory", "zwst_dashboard_territory_rel",
        "wizard_id", "territory_id", string="Sales Territories",
        help="Restrict results to these territories. Leave empty for all.",
    )
    employee_id = fields.Many2one(
        "hr.employee", string="Sales Officer",
        help="When set, restricts territories to those where this employee "
             "is the assigned Sales Officer.",
    )

    result_line_ids = fields.One2many(
        "sales.zone.achievement.dashboard.line",
        "wizard_id",
        string="Result",
        readonly=True,
    )

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError(_(
                    "End Date cannot be earlier than Start Date."))

    @api.onchange("target_id")
    def _onchange_target_id(self):
        if self.target_id:
            self.target_type = self.target_id.target_type
            self.date_from = self.target_id.date_start
            self.date_to = self.target_id.date_end

    @api.onchange("employee_id")
    def _onchange_employee_id(self):
        if self.employee_id:
            territories = self.env["sale.territory"].search([
                ("so_employee_id", "=", self.employee_id.id),
            ])
            self.territory_ids = [(6, 0, territories.ids)]
        else:
            self.territory_ids = [(5, 0, 0)]

    # ----- helpers ---------------------------------------------------------

    def _resolve_territories(self):
        """Pre-resolve the set of territory ids the report covers, expanded
        from the selected ``zone_level`` filters / employee filter. When the
        user picked no territories, returns ``False`` to mean "all"."""
        self.ensure_one()
        territories = self.territory_ids
        if not territories and self.employee_id:
            territories = self.env["sale.territory"].search([
                ("so_employee_id", "=", self.employee_id.id),
            ])
        return territories or False

    def _achievement_sql(self, partner_field):
        """Return (sql, params) for the achievement query bucketed by
        ``granularity`` and grouped by ``partner_field``."""
        params = {
            "date_from": self.date_from,
            "date_to":   self.date_to,
            "trunc":     self.granularity,
        }
        territory_filter = ""
        territories = self._resolve_territories()
        if territories:
            params["territory_ids"] = tuple(territories.ids) or (0,)
            territory_filter = "AND rp.sale_territory_id IN %(territory_ids)s"

        if self.target_type == "sales":
            sql = """
                SELECT date_trunc(%(trunc)s, amv.invoice_date)::date AS bucket,
                       rp.{partner_field} AS zone_id,
                       COALESCE(SUM(amv.amount_total), 0.0) AS achievement
                FROM account_move amv
                JOIN res_partner rp ON rp.id = amv.partner_id
                WHERE amv.state = 'posted'
                  AND amv.type = 'out_invoice'
                  AND DATE(amv.invoice_date) BETWEEN %(date_from)s AND %(date_to)s
                  AND rp.{partner_field} IS NOT NULL
                  {tf}
                GROUP BY bucket, rp.{partner_field}
                ORDER BY bucket, rp.{partner_field}
            """.format(partner_field=partner_field, tf=territory_filter)
        else:
            sql = """
                SELECT date_trunc(%(trunc)s, ap.payment_date)::date AS bucket,
                       rp.{partner_field} AS zone_id,
                       COALESCE(SUM(ap.amount), 0.0) AS achievement
                FROM account_payment ap
                JOIN res_partner rp ON rp.id = ap.partner_id
                WHERE ap.state = 'posted'
                  AND ap.payment_type = 'inbound'
                  AND ap.partner_type = 'customer'
                  AND DATE(ap.payment_date) BETWEEN %(date_from)s AND %(date_to)s
                  AND rp.{partner_field} IS NOT NULL
                  {tf}
                GROUP BY bucket, rp.{partner_field}
                ORDER BY bucket, rp.{partner_field}
            """.format(partner_field=partner_field, tf=territory_filter)
        return sql, params

    def _target_amount_map(self):
        """Return {zone_id: aggregated_target_amount} for the current
        ``zone_level`` so the dashboard can show target alongside
        achievement."""
        Line = self.env["sales.zone.target.line"].sudo()
        domain = [
            ("target_type", "=", self.target_type),
            ("date_start", "<=", self.date_to),
            ("date_end",   ">=", self.date_from),
            ("state", "in", ("active", "closed")),
        ]
        if self.target_id:
            domain.append(("target_id", "=", self.target_id.id))
        lines = Line.search(domain)
        if self.territory_ids:
            lines = lines.filtered(
                lambda l: l.leaf_zone_id.id in self.territory_ids.ids)
        agg = {}
        field_map = {
            "territory": "leaf_zone_id",
            "area":      "sale_area_id",
            "region":    "sale_region_id",
            "division":  "sale_division_id",
            "cluster":   "sale_cluster_id",
        }
        f = field_map[self.zone_level]
        for line in lines:
            zone_rec = line[f]
            if not zone_rec:
                continue
            agg.setdefault(zone_rec.id, 0.0)
            agg[zone_rec.id] += line.target_amount
        return agg

    # ----- main entry point ------------------------------------------------

    def action_compute(self):
        self.ensure_one()
        partner_field, zone_model = _ZONE_LEVEL_MAP[self.zone_level]
        sql, params = self._achievement_sql(partner_field)
        self.env.cr.execute(sql, params)
        rows = self.env.cr.dictfetchall()

        Line = self.env["sales.zone.achievement.dashboard.line"].sudo()
        self.result_line_ids.unlink()

        target_map = self._target_amount_map()
        Zone = self.env[zone_model].sudo()

        vals_list = []
        for row in rows:
            zone_id = row["zone_id"]
            if not zone_id:
                continue
            zone_rec = Zone.browse(zone_id)
            zone_name = zone_rec.display_name if zone_rec.exists() else _("Unknown")
            bucket = row["bucket"]
            achievement = row["achievement"] or 0.0
            vals_list.append({
                "wizard_id":    self.id,
                "bucket_date":  bucket,
                "bucket_label": self._format_bucket(bucket),
                "zone_id":      zone_id,
                "zone_name":    zone_name,
                "target_amount":     target_map.get(zone_id, 0.0),
                "achievement_amount": achievement,
            })
        if vals_list:
            Line.create(vals_list)

        return {
            "type":      "ir.actions.act_window",
            "name":      _("Achievement Dashboard"),
            "res_model": self._name,
            "view_mode": "form",
            "res_id":    self.id,
            "target":    "new",
            "context":   self.env.context,
        }

    def action_view_graph(self):
        self.ensure_one()
        return {
            "type":      "ir.actions.act_window",
            "name":      _("Achievement Dashboard"),
            "res_model": "sales.zone.achievement.dashboard.line",
            "view_mode": "graph,pivot,tree",
            "domain":    [("wizard_id", "=", self.id)],
        }

    def _format_bucket(self, bucket):
        if not bucket:
            return ""
        if self.granularity == "day":
            return bucket.strftime("%Y-%m-%d")
        if self.granularity == "week":
            return bucket.strftime("W%V %Y")
        if self.granularity == "month":
            return bucket.strftime("%b %Y")
        if self.granularity == "year":
            return bucket.strftime("%Y")
        return str(bucket)


class AchievementDashboardLine(models.TransientModel):
    _name = "sales.zone.achievement.dashboard.line"
    _description = "Sales Zone Achievement Dashboard Result Row"
    _order = "bucket_date, zone_name"

    wizard_id = fields.Many2one(
        "sales.zone.achievement.dashboard.wizard",
        ondelete="cascade",
        required=True,
        index=True,
    )
    bucket_date = fields.Date(string="Bucket", required=True, index=True)
    bucket_label = fields.Char(string="Period")
    zone_id = fields.Integer(string="Zone Id", required=True)
    zone_name = fields.Char(string="Zone")
    target_amount = fields.Float(string="Target")
    achievement_amount = fields.Float(string="Achievement")
    variance = fields.Float(string="Variance", compute="_compute_variance", store=False)

    @api.depends("target_amount", "achievement_amount")
    def _compute_variance(self):
        for rec in self:
            rec.variance = (rec.target_amount or 0.0) - (rec.achievement_amount or 0.0)
