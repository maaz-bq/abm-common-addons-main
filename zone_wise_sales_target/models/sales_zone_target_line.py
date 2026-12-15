import logging
from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .sales_zone_target import TARGET_TYPE_SELECTION


_logger = logging.getLogger(__name__)


# Maps a target_type to (sql_template, bind_label).
# Templates are parameterised by partner-zone field; we use sale_territory_id
# directly here because the leaf is always Sales Territory in V1.
_SALES_ACHIEVEMENT_SQL = """
    SELECT rp.sale_territory_id AS zone_id,
           COALESCE(SUM(amv.amount_total), 0.0) AS achievement
    FROM account_move amv
    JOIN res_partner rp ON rp.id = amv.partner_id
    WHERE amv.state = 'posted'
      AND amv.type = 'out_invoice'
      AND DATE(amv.invoice_date) BETWEEN %(date_start)s AND %(date_end)s
      AND rp.sale_territory_id IN %(zone_ids)s
    GROUP BY rp.sale_territory_id
"""

_COLLECTION_ACHIEVEMENT_SQL = """
    SELECT rp.sale_territory_id AS zone_id,
           COALESCE(SUM(ap.amount), 0.0) AS achievement
    FROM account_payment ap
    JOIN res_partner rp ON rp.id = ap.partner_id
    WHERE ap.state = 'posted'
      AND ap.payment_type = 'inbound'
      AND ap.partner_type = 'customer'
      AND DATE(ap.payment_date) BETWEEN %(date_start)s AND %(date_end)s
      AND rp.sale_territory_id IN %(zone_ids)s
    GROUP BY rp.sale_territory_id
"""


class SalesZoneTargetLine(models.Model):
    _name = "sales.zone.target.line"
    _description = "Zone Wise Sales / Collection Target Line"
    _order = "target_id, sale_area_id, leaf_zone_id"

    target_id = fields.Many2one(
        "sales.zone.target",
        string="Target",
        required=True,
        ondelete="cascade",
        index=True,
    )

    # ---- related (stored) from header --------------------------------------
    target_type = fields.Selection(
        TARGET_TYPE_SELECTION,
        related="target_id.target_type",
        store=True,
        readonly=True,
        index=True,
    )
    date_start = fields.Date(related="target_id.date_start", store=True, readonly=True)
    date_end = fields.Date(related="target_id.date_end", store=True, readonly=True)
    state = fields.Selection(
        related="target_id.state",
        store=True,
        readonly=True,
        index=True,
    )
    company_id = fields.Many2one(
        related="target_id.company_id",
        store=True,
        readonly=True,
        index=True,
    )
    currency_id = fields.Many2one(
        related="target_id.currency_id",
        store=True,
        readonly=True,
    )

    # ---- leaf zone + ancestors --------------------------------------------
    leaf_zone_id = fields.Many2one(
        "sale.territory",
        string="Sales Territory",
        required=True,
        index=True,
        ondelete="restrict",
    )
    sale_area_id = fields.Many2one(
        "sale.area",
        string="Sales Area",
        related="leaf_zone_id.sale_area_id",
        store=True,
        readonly=True,
        index=True,
    )
    sale_region_id = fields.Many2one(
        "sale.region",
        string="Sales Region",
        related="leaf_zone_id.sale_region_id",
        store=True,
        readonly=True,
        index=True,
    )
    sale_division_id = fields.Many2one(
        "sale.division",
        string="Sales Division",
        related="leaf_zone_id.sale_division_id",
        store=True,
        readonly=True,
        index=True,
    )
    sale_cluster_id = fields.Many2one(
        "sale.cluster",
        string="Cluster",
        related="leaf_zone_id.sale_cluster_id",
        store=True,
        readonly=True,
        index=True,
    )
    country_id = fields.Many2one(
        "res.country",
        string="Country",
        related="leaf_zone_id.country_id",
        store=True,
        readonly=True,
    )

    responsible_employee_id = fields.Many2one(
        "hr.employee",
        string="Sales Officer",
        related="leaf_zone_id.so_employee_id",
        store=True,
        readonly=True,
        help="Sales Officer currently assigned to this territory.",
    )

    # ---- amounts ----------------------------------------------------------
    target_amount = fields.Monetary(
        string="Target Amount",
        required=True,
        currency_field="currency_id",
    )
    achievement_amount = fields.Monetary(
        string="Achievement Amount",
        readonly=True,
        default=0.0,
        currency_field="currency_id",
        copy=False,
    )
    variance = fields.Monetary(
        string="Variance",
        compute="_compute_progress",
        store=True,
        currency_field="currency_id",
        help="Target Amount - Achievement Amount.",
    )
    last_refresh_at = fields.Datetime(
        string="Last Refresh",
        readonly=True,
        copy=False,
    )

    _sql_constraints = [
        (
            "uniq_target_leaf",
            "unique(target_id, leaf_zone_id)",
            "Each Sales Territory can appear at most once per target.",
        ),
    ]

    # ----- computes --------------------------------------------------------

    @api.depends("target_amount", "achievement_amount")
    def _compute_progress(self):
        for rec in self:
            rec.variance = rec.target_amount - rec.achievement_amount

    # ----- guards ----------------------------------------------------------

    @api.constrains("target_amount")
    def _check_target_amount(self):
        for rec in self:
            if rec.target_amount < 0:
                raise ValidationError(_(
                    "Target Amount on '%s' cannot be negative.")
                    % rec.leaf_zone_id.display_name)

    # ----- recompute -------------------------------------------------------

    def _recompute_achievement(self):
        """Refresh ``achievement_amount`` for every record in ``self``.

        Strategy:
          1. Group records by (target_type, date_start, date_end) so each
             distinct period+kind incurs only one SQL round-trip.
          2. Within each bucket, run a single GROUP BY rp.sale_territory_id
             SQL filtered by IN %(zone_ids)s.
          3. Write the result back per record.

        Records whose header is in (cancelled) state are skipped; the call
        is idempotent (re-running yields the same totals).
        """
        if not self:
            return
        # Skip context guard for bulk imports / migrations.
        if self.env.context.get("ZWST_SKIP_REFRESH"):
            return

        eligible = self.filtered(lambda r: r.state != "cancelled")
        if not eligible:
            return

        groups = defaultdict(list)
        for rec in eligible:
            if not (rec.date_start and rec.date_end and rec.leaf_zone_id):
                continue
            key = (rec.target_type, rec.date_start, rec.date_end)
            groups[key].append(rec)

        now = fields.Datetime.now()
        for (target_type, date_start, date_end), records in groups.items():
            zone_ids = tuple(r.leaf_zone_id.id for r in records) or (0,)
            sql = (_SALES_ACHIEVEMENT_SQL
                   if target_type == "sales"
                   else _COLLECTION_ACHIEVEMENT_SQL)
            params = {
                "date_start": date_start,
                "date_end": date_end,
                "zone_ids": zone_ids,
            }
            self.env.cr.execute(sql, params)
            totals = {row["zone_id"]: row["achievement"]
                      for row in self.env.cr.dictfetchall()}
            for rec in records:
                amount = totals.get(rec.leaf_zone_id.id, 0.0)
                rec.with_context(ZWST_SKIP_REFRESH=True).write({
                    "achievement_amount": amount,
                    "last_refresh_at": now,
                })

    # ----- cron entry point ------------------------------------------------

    @api.model
    def _cron_refresh_active(self):
        """Nightly safety net: recompute every line whose header is active."""
        active_lines = self.search([("state", "=", "active")])
        if not active_lines:
            return
        _logger.info("[zone_wise_sales_target] cron refreshing %d active "
                     "target lines", len(active_lines))
        active_lines._recompute_achievement()
        active_lines.mapped("target_id").write({
            "last_refresh_at": fields.Datetime.now(),
        })

    # ----- smart-buttons ---------------------------------------------------

    def action_open_partners(self):
        self.ensure_one()
        return {
            "name": _("Customers in %s") % self.leaf_zone_id.display_name,
            "type": "ir.actions.act_window",
            "res_model": "res.partner",
            "view_mode": "tree,form",
            "domain": [
                ("sale_territory_id", "=", self.leaf_zone_id.id),
                ("customer_rank", ">", 0),
            ],
            "context": {
                "default_sale_territory_id": self.leaf_zone_id.id,
            },
        }
