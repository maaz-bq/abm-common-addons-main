from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import formatLang, html_escape


TARGET_TYPE_SELECTION = [
    ("sales", "Sales Target"),
    ("collection", "Collection Target"),
]

STATE_SELECTION = [
    ("draft", "Draft"),
    ("active", "Active"),
    ("closed", "Closed"),
    ("cancelled", "Cancelled"),
]


class SalesZoneTarget(models.Model):
    _name = "sales.zone.target"
    _description = "Zone Wise Sales / Collection Target"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_start desc, id desc"

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        index=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    target_type = fields.Selection(
        TARGET_TYPE_SELECTION,
        string="Target Type",
        required=True,
        default="sales",
        tracking=True,
    )
    date_start = fields.Date(string="Start Date", required=True, tracking=True)
    date_end = fields.Date(string="End Date", required=True, tracking=True)
    state = fields.Selection(
        STATE_SELECTION,
        string="Status",
        default="draft",
        readonly=True,
        tracking=True,
        copy=False,
    )

    line_ids = fields.One2many(
        "sales.zone.target.line",
        "target_id",
        string="Target Lines",
        copy=True,
    )

    total_target_amount = fields.Monetary(
        string="Total Target",
        compute="_compute_totals",
        store=True,
        currency_field="currency_id",
    )
    total_achievement_amount = fields.Monetary(
        string="Total Achievement",
        compute="_compute_totals",
        store=True,
        currency_field="currency_id",
    )
    total_variance = fields.Monetary(
        string="Variance",
        compute="_compute_totals",
        store=True,
        currency_field="currency_id",
        help="Total Target - Total Achievement.",
    )
    line_count = fields.Integer(
        string="Line Count",
        compute="_compute_totals",
        store=True,
    )
    # Host field for the progressbar widget only (do not repeat total_target_amount
    # in the view — Odoo merges field definitions and would turn the monetary
    # line into a progressbar as well).
    achievement_progressbar_value = fields.Float(
        string="Achievement vs Target",
        compute="_compute_totals",
        store=False,
        digits=(16, 2),
    )

    last_refresh_at = fields.Datetime(
        string="Last Refresh",
        readonly=True,
        copy=False,
        help="Timestamp of the most recent achievement refresh.",
    )

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="company_id.currency_id",
        string="Currency",
        readonly=True,
    )

    _sql_constraints = [
        (
            "uniq_name_company",
            "unique(name, company_id)",
            "Target reference must be unique per company.",
        ),
    ]

    # ----- create / unlink overrides -----------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "zone.wise.sales.target"
                ) or _("New")
        return super().create(vals_list)

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancelled"):
                raise UserError(
                    _("Cannot delete '%s' while it is %s. "
                      "Cancel or reset to draft first.")
                    % (rec.display_name, dict(STATE_SELECTION).get(rec.state))
                )
        return super().unlink()

    # ----- computes ----------------------------------------------------------

    @api.depends(
        "line_ids",
        "line_ids.target_amount",
        "line_ids.achievement_amount",
    )
    def _compute_totals(self):
        for rec in self:
            target_total = sum(rec.line_ids.mapped("target_amount"))
            ach_total = sum(rec.line_ids.mapped("achievement_amount"))
            rec.total_target_amount = target_total
            rec.total_achievement_amount = ach_total
            rec.total_variance = target_total - ach_total
            rec.line_count = len(rec.line_ids)
            rec.achievement_progressbar_value = float(ach_total or 0.0)

    # ----- constraints -------------------------------------------------------

    @api.constrains("date_start", "date_end")
    def _check_dates(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_end < rec.date_start:
                raise ValidationError(
                    _("End Date (%s) cannot be earlier than Start Date (%s).")
                    % (rec.date_end, rec.date_start)
                )

    @api.constrains("state", "target_type", "date_start", "date_end", "company_id")
    def _check_no_overlap_active(self):
        """Two active targets of the same type cannot overlap in the same company.

        Draft / closed / cancelled records are exempt so historic records remain
        valid and several drafts can be prepared in parallel.
        """
        for rec in self:
            if rec.state != "active":
                continue
            if not (rec.date_start and rec.date_end):
                continue
            conflict = self.sudo().search([
                ("id", "!=", rec.id),
                ("state", "=", "active"),
                ("target_type", "=", rec.target_type),
                ("company_id", "=", rec.company_id.id),
                ("date_start", "<=", rec.date_end),
                ("date_end", ">=", rec.date_start),
            ], limit=1)
            if conflict:
                raise ValidationError(
                    _("An active %(kind)s already overlaps this period: "
                      "%(other)s (%(s)s -> %(e)s).")
                    % {
                        "kind": dict(TARGET_TYPE_SELECTION).get(rec.target_type),
                        "other": conflict.display_name,
                        "s": conflict.date_start,
                        "e": conflict.date_end,
                    }
                )

    # ----- onchanges ---------------------------------------------------------

    @api.onchange("date_start")
    def _onchange_date_start(self):
        if self.date_start and self.date_end and self.date_end < self.date_start:
            self.date_end = self.date_start

    # ----- workflow buttons --------------------------------------------------

    def _assert_no_overlap_before_activation(self):
        """Pre-flight overlap check used by :meth:`action_confirm`.

        Mirrors :meth:`_check_no_overlap_active` but runs BEFORE the state
        transition so that a conflicting Draft target is never partially
        written to the DB as ``active`` (which would otherwise survive any
        :class:`~odoo.exceptions.ValidationError` raised from the
        ``@api.constrains`` since constraint failures do not roll back
        savepoints in tests).
        """
        for rec in self:
            if not (rec.date_start and rec.date_end):
                continue
            conflict = self.sudo().search([
                ("id", "!=", rec.id),
                ("state", "=", "active"),
                ("target_type", "=", rec.target_type),
                ("company_id", "=", rec.company_id.id),
                ("date_start", "<=", rec.date_end),
                ("date_end", ">=", rec.date_start),
            ], limit=1)
            if conflict:
                raise ValidationError(
                    _("An active %(kind)s already overlaps this period: "
                      "%(other)s (%(s)s -> %(e)s).")
                    % {
                        "kind": dict(TARGET_TYPE_SELECTION).get(rec.target_type),
                        "other": conflict.display_name,
                        "s": conflict.date_start,
                        "e": conflict.date_end,
                    }
                )

    def action_confirm(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Only Draft targets can be confirmed."))
            if not rec.line_ids:
                raise UserError(_(
                    "Add at least one target line before confirming '%s'.")
                    % rec.display_name)
            if any(l.target_amount <= 0 for l in rec.line_ids):
                raise UserError(_(
                    "Every target line must have a positive target amount."))
            rec._assert_no_overlap_before_activation()
            rec.state = "active"
            rec.line_ids._recompute_achievement()
            rec.last_refresh_at = fields.Datetime.now()
        return True

    def action_close(self):
        for rec in self:
            if rec.state != "active":
                raise UserError(_("Only Active targets can be closed."))
            rec.state = "closed"
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state == "closed":
                raise UserError(_("Closed targets cannot be cancelled."))
            rec.state = "cancelled"
        return True

    def action_reset_to_draft(self):
        for rec in self:
            if rec.state != "cancelled":
                raise UserError(_(
                    "Only cancelled targets can be reset to draft. "
                    "Use Reopen to undo an accidental close."))
            rec.state = "draft"
        return True

    def action_reopen(self):
        """Open the reopen wizard (closed targets only)."""
        self.ensure_one()
        if self.state != "closed":
            raise UserError(_("Only closed targets can be reopened."))
        return {
            "name": _("Reopen Target"),
            "type": "ir.actions.act_window",
            "res_model": "sales.zone.target.reopen.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_target_id": self.id},
        }

    def _reopen_with_reason(self, reason):
        """Transition closed -> draft and post an audit note to the chatter."""
        for rec in self:
            if rec.state != "closed":
                raise UserError(_("Only closed targets can be reopened."))
            if not reason:
                raise UserError(_("A reason is required to reopen this target."))
            body = rec._prepare_reopen_chatter_body(reason)
            rec.message_post(body=body, subtype_xmlid="mail.mt_note")
            rec.state = "draft"
        return True

    def _prepare_reopen_chatter_body(self, reason):
        """Build HTML chatter body with per-territory snapshot."""
        self.ensure_one()
        user = self.env.user
        now_utc = fields.Datetime.now()
        now_local = fields.Datetime.context_timestamp(self, now_utc)
        when_str = fields.Datetime.to_string(now_local)

        currency = self.currency_id
        rows = []
        for line in self.line_ids.sorted("leaf_zone_id"):
            territory = html_escape(line.leaf_zone_id.display_name or _("N/A"))
            target_amt = formatLang(
                self.env, line.target_amount or 0.0,
                currency_obj=currency,
            )
            ach_amt = formatLang(
                self.env, line.achievement_amount or 0.0,
                currency_obj=currency,
            )
            rows.append(
                "<tr><td>%s</td><td style=\"text-align:right\">%s</td>"
                "<td style=\"text-align:right\">%s</td></tr>"
                % (territory, target_amt, ach_amt)
            )

        table = (
            "<table class=\"table table-sm o_main_table\">"
            "<thead><tr>"
            "<th>%s</th><th style=\"text-align:right\">%s</th>"
            "<th style=\"text-align:right\">%s</th>"
            "</tr></thead><tbody>%s</tbody></table>"
            % (
                html_escape(_("Sales Territory")),
                html_escape(_("Target")),
                html_escape(_("Achievement")),
                "".join(rows) if rows else (
                    "<tr><td colspan=\"3\">%s</td></tr>"
                    % html_escape(_("No target lines."))
                ),
            )
        )

        kind = dict(TARGET_TYPE_SELECTION).get(self.target_type, self.target_type)
        return (
            "<p><strong>%s</strong></p>"
            "<ul>"
            "<li><strong>%s:</strong> %s</li>"
            "<li><strong>%s:</strong> %s</li>"
            "<li><strong>%s:</strong> %s</li>"
            "<li><strong>%s:</strong> %s &rarr; %s</li>"
            "<li><strong>%s:</strong> %s</li>"
            "</ul>"
            "%s"
            "<p><strong>%s:</strong> %s</p>"
            "<p><em>%s</em></p>"
        ) % (
            html_escape(_("Target reopened to draft")),
            html_escape(_("User")), html_escape(user.display_name),
            html_escape(_("Date/time")), html_escape(when_str),
            html_escape(_("Target")), html_escape(self.display_name),
            html_escape(_("Transition")), html_escape(_("Closed")),
            html_escape(_("Draft")),
            html_escape(_("Target type")), html_escape(kind),
            table,
            html_escape(_("Reason")), html_escape(reason),
            html_escape(_(
                "Achievement per territory above reflects values at reopen. "
                "Confirming the target will refresh achievement from live data."
            )),
        )

    def action_refresh_achievement(self):
        """Manual refresh button on the target form."""
        for rec in self:
            rec.line_ids._recompute_achievement()
            rec.last_refresh_at = fields.Datetime.now()
        return True

    def action_view_lines(self):
        self.ensure_one()
        return {
            "name": _("Target Lines"),
            "type": "ir.actions.act_window",
            "res_model": "sales.zone.target.line",
            "view_mode": "tree,form,pivot,graph",
            "domain": [("target_id", "=", self.id)],
            "context": {"default_target_id": self.id},
        }
