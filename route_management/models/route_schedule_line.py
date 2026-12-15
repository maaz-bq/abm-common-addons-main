from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


_STRUCTURE_FIELDS = frozenset({
    "schedule_id",
    "schedule_date",
    "employee_id",
    "route_id",
})


class RouteScheduleLine(models.Model):
    _name = "route.schedule.line"
    _description = "Route Schedule Line"
    _order = "schedule_date, employee_id, id"

    schedule_id = fields.Many2one(
        "route.schedule",
        string="Schedule",
        required=True,
        ondelete="cascade",
        index=True,
    )
    schedule_date = fields.Date(string="Date", required=True, index=True)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Sales Officer",
        required=True,
        ondelete="restrict",
        index=True,
        domain="[('current_designation', '=', 'so')]",
    )
    route_id = fields.Many2one(
        "route.route",
        string="Route",
        ondelete="restrict",
        index=True,
    )
    company_id = fields.Many2one(
        related="schedule_id.company_id",
        store=True,
        readonly=True,
    )
    visit_ids = fields.One2many(
        "route.schedule.visit",
        "schedule_line_id",
        string="Customer Visits",
    )
    visit_count = fields.Integer(
        string="Visits",
        compute="_compute_visit_count",
    )

    @api.depends("visit_ids")
    def _compute_visit_count(self):
        for rec in self:
            rec.visit_count = len(rec.visit_ids)

    def _ensure_structure_editable(self):
        """Block structural changes while the parent schedule is running."""
        running = self.mapped("schedule_id").filtered(
            lambda schedule: schedule.state == "running"
        )
        if running:
            raise UserError(
                _(
                    "Schedule %s is running. Reset it to draft before changing "
                    "dates or routes."
                )
                % ", ".join(running.mapped("name"))
            )

    @api.model_create_multi
    def create(self, vals_list):
        schedules = self.env["route.schedule"].browse(
            [vals["schedule_id"] for vals in vals_list if vals.get("schedule_id")]
        )
        if any(schedule.state == "running" for schedule in schedules):
            raise UserError(
                _(
                    "Cannot add schedule lines while the schedule is running. "
                    "Reset it to draft first."
                )
            )
        lines = super().create(vals_list)
        lines._sync_visits_from_route()
        return lines

    def write(self, vals):
        if set(vals) & _STRUCTURE_FIELDS:
            self._ensure_structure_editable()
        if vals.get("schedule_id"):
            schedule = self.env["route.schedule"].browse(vals["schedule_id"])
            if schedule.state == "running" and set(vals) & _STRUCTURE_FIELDS:
                schedule._ensure_editable()
        res = super().write(vals)
        if "route_id" in vals:
            self.invalidate_cache(fnames=["route_id"])
            self._sync_visits_from_route()
        return res

    def unlink(self):
        self._ensure_structure_editable()
        return super().unlink()

    @api.onchange("employee_id")
    def _onchange_employee_id(self):
        if not self.employee_id:
            self.route_id = False
            return
        routes = self.employee_id.route_ids.filtered("active")
        if self.route_id and self.route_id not in routes:
            self.route_id = False
        if not self.route_id and len(routes) == 1:
            self.route_id = routes

    @api.constrains("schedule_date", "schedule_id")
    def _check_date_in_range(self):
        for rec in self:
            schedule = rec.schedule_id
            if not schedule.date_start or not schedule.date_end:
                continue
            if rec.schedule_date < schedule.date_start or rec.schedule_date > schedule.date_end:
                raise ValidationError(
                    _("Schedule line date must be between %s and %s.")
                    % (schedule.date_start, schedule.date_end)
                )

    def _initial_visit_state(self):
        self.ensure_one()
        if self.schedule_id.state == "running":
            return "planned"
        return "draft"

    def _sync_visits_from_route(self):
        Visit = self.env["route.schedule.visit"]
        for line in self:
            if not line.route_id:
                line.visit_ids.filtered(lambda v: v.state == "draft").unlink()
                continue

            points = line.route_id.point_ids.sorted(key=lambda p: (p.sequence, p.id))
            partner_ids_on_route = set(points.mapped("partner_id").ids)

            stale_draft = line.visit_ids.filtered(
                lambda v, allowed=partner_ids_on_route: v.state == "draft"
                and v.partner_id.id not in allowed
            )
            if stale_draft:
                stale_draft.unlink()
            line.invalidate_cache(fnames=["visit_ids"])

            existing = {
                visit.partner_id.id: visit for visit in line.visit_ids
            }
            initial_state = line._initial_visit_state()
            for point in points:
                partner = point.partner_id
                visit = existing.get(partner.id)
                if visit:
                    updates = {}
                    if visit.sequence != point.sequence:
                        updates["sequence"] = point.sequence
                    if visit.route_point_id != point:
                        updates["route_point_id"] = point.id
                    if updates:
                        visit.write(updates)
                    continue
                Visit.create({
                    "schedule_line_id": line.id,
                    "route_point_id": point.id,
                    "partner_id": partner.id,
                    "sequence": point.sequence,
                    "state": initial_state,
                })
