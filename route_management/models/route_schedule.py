from datetime import timedelta

from lxml import etree

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class RouteSchedule(models.Model):
    _name = "route.schedule"
    _description = "Route Schedule"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_start desc, id desc"

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Sales Officer",
        tracking=True,
        index=True,
        ondelete="restrict",
        domain="[('current_designation', '=', 'so')]",
        help="Sales officer this schedule is for.",
    )
    date_start = fields.Date(string="Start Date", required=True, tracking=True)
    date_end = fields.Date(string="End Date", required=True, tracking=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("running", "Running"),
        ],
        string="Status",
        default="draft",
        required=True,
        copy=False,
        tracking=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    line_ids = fields.One2many(
        "route.schedule.line",
        "schedule_id",
        string="Schedule Lines",
        copy=True,
    )
    line_count = fields.Integer(
        string="Lines",
        compute="_compute_line_count",
    )
    visit_ids = fields.One2many(
        "route.schedule.visit",
        "schedule_id",
        string="Customer Visits",
    )
    visit_count = fields.Integer(
        string="Visits",
        compute="_compute_visit_count",
    )

    @api.depends("line_ids")
    def _compute_line_count(self):
        for rec in self:
            rec.line_count = len(rec.line_ids)

    @api.depends("visit_ids")
    def _compute_visit_count(self):
        for rec in self:
            rec.visit_count = len(rec.visit_ids)

    @api.model
    def _get_sales_officer_picker_domain(self):
        return self.env["route.route"]._get_sales_officer_picker_domain()

    @api.model
    def get_sales_officer_picker_domain(self):
        return self._get_sales_officer_picker_domain()

    @api.model
    def fields_view_get(self, view_id=None, view_type="form", toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu,
        )
        if view_type != "form":
            return res
        domain_str = str(self._get_sales_officer_picker_domain())
        doc = etree.XML(res["arch"])
        for node in doc.xpath("//sheet/group/group/field[@name='employee_id']"):
            node.set("domain", domain_str)
        res["arch"] = etree.tostring(doc, encoding="unicode")
        return res

    @api.constrains("employee_id")
    def _check_employee_in_allowed_zone(self):
        employees = self.mapped("employee_id")
        if employees:
            self.env["route.route"]._check_sales_officers_in_allowed_zone(employees)

    @api.constrains("date_start", "date_end")
    def _check_dates(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_end < rec.date_start:
                raise ValidationError(_("End Date cannot be earlier than Start Date."))
            date_start = rec.date_start
            date_end = rec.date_end
            out_of_range = rec.line_ids.filtered(
                lambda line, start=date_start, end=date_end: line.schedule_date
                and start
                and end
                and (line.schedule_date < start or line.schedule_date > end)
            )
            if out_of_range:
                raise ValidationError(
                    _("Schedule lines must stay within the start and end dates.")
                )

    @api.constrains("state", "employee_id", "date_start", "date_end")
    def _check_no_overlapping_running_schedule(self):
        for rec in self:
            if rec.state != "running":
                continue
            if not rec.employee_id or not rec.date_start or not rec.date_end:
                continue
            overlapping = self.search(
                [
                    ("id", "!=", rec.id),
                    ("state", "=", "running"),
                    ("employee_id", "=", rec.employee_id.id),
                    ("date_start", "<=", rec.date_end),
                    ("date_end", ">=", rec.date_start),
                ],
                limit=1,
            )
            if overlapping:
                raise ValidationError(
                    _(
                        "%(employee)s already has a running schedule (%(other)s) "
                        "covering %(start)s to %(end)s. Running schedules of the "
                        "same sales officer cannot overlap."
                    )
                    % {
                        "employee": rec.employee_id.display_name,
                        "other": overlapping.name,
                        "start": overlapping.date_start,
                        "end": overlapping.date_end,
                    }
                )

    def _ensure_editable(self):
        """Block any content change while the schedule is running."""
        running = self.filtered(lambda rec: rec.state == "running")
        if running:
            raise UserError(
                _(
                    "%s is running and cannot be modified. Reset it to draft first."
                )
                % ", ".join(running.mapped("name"))
            )

    # Changing the status itself (and chatter data) stays possible while running.
    _EDITABLE_WHILE_RUNNING = {
        "state",
        "message_follower_ids",
        "message_ids",
        "message_main_attachment_id",
        "activity_ids",
    }

    def unlink(self):
        self._ensure_editable()
        return super().unlink()

    def action_start(self):
        Visit = self.env["route.schedule.visit"]
        for rec in self:
            if rec.state == "running":
                continue
            if not rec.line_ids:
                raise UserError(
                    _("Generate the schedule lines before starting the schedule.")
                )
            draft_visits = Visit.search([
                ("schedule_id", "=", rec.id),
                ("state", "=", "draft"),
            ])
            if draft_visits:
                draft_visits.write({"state": "planned"})
            rec.state = "running"
        return True

    def action_reset_to_draft(self):
        Visit = self.env["route.schedule.visit"]
        for rec in self:
            in_progress = Visit.search_count([
                ("schedule_id", "=", rec.id),
                ("state", "=", "in_progress"),
            ])
            if in_progress:
                raise UserError(
                    _(
                        "Cannot reset schedule %s to draft while %s customer "
                        "visit(s) are in progress."
                    )
                    % (rec.name, in_progress)
                )
        self.write({"state": "draft"})
        planned_visits = Visit.search([
            ("schedule_id", "in", self.ids),
            ("state", "=", "planned"),
        ])
        if planned_visits:
            planned_visits.write({"state": "draft"})
        return True

    @api.model_create_multi
    def create(self, vals_list):
        Route = self.env["route.route"]
        for vals in vals_list:
            if not vals.get("name") or vals.get("name") == _("New"):
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code("route.schedule") or _("New")
                )
            if vals.get("employee_id"):
                employee = self.env["hr.employee"].browse(vals["employee_id"])
                Route._check_sales_officers_in_allowed_zone(employee)
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("employee_id"):
            employee = self.env["hr.employee"].browse(vals["employee_id"])
            self.env["route.route"]._check_sales_officers_in_allowed_zone(employee)
        if set(vals) - self._EDITABLE_WHILE_RUNNING:
            self._ensure_editable()
        return super().write(vals)

    def action_generate_lines(self):
        self._ensure_editable()
        for rec in self:
            if not rec.employee_id:
                raise UserError(_("Select a sales officer first."))
            if not rec.date_start or not rec.date_end:
                raise UserError(_("Set the start and end dates first."))
            if rec.date_end < rec.date_start:
                raise UserError(_("End Date cannot be earlier than Start Date."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Generate Schedule Lines"),
            "res_model": "route.schedule.generate.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_schedule_id": self.id},
        }

    def action_clear_all_lines(self):
        self._ensure_editable()
        self.line_ids.unlink()
        return True

    def _get_employee_routes_for_schedule(self):
        """Validated, active routes assigned to this schedule's sales officer."""
        self.ensure_one()
        if not self.employee_id:
            return self.env["route.route"]
        return self.employee_id.route_ids.filtered(
            lambda route: route.active and route.state == "validated"
        ).sorted(key=lambda route: (route.name or "", route.id))

    def _apply_schedule_lines(self, generation_mode, ordered_routes=None, weekly_map=None):
        """Replace schedule lines using rotation or weekly generation rules."""
        self.ensure_one()
        self._ensure_editable()
        if not self.employee_id:
            raise UserError(_("Select a sales officer first."))
        if not self.date_start or not self.date_end:
            raise UserError(_("Set the start and end dates first."))
        if self.date_end < self.date_start:
            raise UserError(_("End Date cannot be earlier than Start Date."))

        Line = self.env["route.schedule.line"]
        employee = self.employee_id
        ordered_routes = ordered_routes or self.env["route.route"]
        weekly_map = weekly_map or {}
        route_count = len(ordered_routes)

        self.line_ids.unlink()
        vals_list = []
        current = self.date_start
        day_index = 0
        while current <= self.date_end:
            if generation_mode == "rotation":
                route_id = (
                    ordered_routes[day_index % route_count].id
                    if route_count
                    else False
                )
                day_index += 1
            elif generation_mode == "weekly":
                route = weekly_map.get(current.weekday())
                if not route:
                    current = current + timedelta(days=1)
                    continue
                route_id = route.id
            else:
                raise UserError(_("Unknown schedule generation mode."))
            vals_list.append({
                "schedule_id": self.id,
                "schedule_date": current,
                "employee_id": employee.id,
                "route_id": route_id,
            })
            current = current + timedelta(days=1)
        if vals_list:
            Line.create(vals_list)

    def _generate_default_lines(self):
        """Backward-compatible helper: rotate employee routes in name order."""
        self.ensure_one()
        self._apply_schedule_lines(
            "rotation",
            ordered_routes=self._get_employee_routes_for_schedule(),
        )
