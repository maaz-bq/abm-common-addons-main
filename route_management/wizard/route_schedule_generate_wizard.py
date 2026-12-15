from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Python weekday index (Mon=0 … Sun=6) for each weekly route field.
_WEEKLY_ROUTE_FIELDS = (
    ("mon_route_id", 0),
    ("tue_route_id", 1),
    ("wed_route_id", 2),
    ("thu_route_id", 3),
    ("fri_route_id", 4),
    ("sat_route_id", 5),
    ("sun_route_id", 6),
)


class RouteScheduleGenerateWizard(models.TransientModel):
    _name = "route.schedule.generate.wizard"
    _description = "Generate Route Schedule Lines"

    schedule_id = fields.Many2one(
        "route.schedule",
        string="Schedule",
        required=True,
        ondelete="cascade",
    )
    employee_id = fields.Many2one(
        related="schedule_id.employee_id",
        string="Sales Officer",
        readonly=True,
    )
    date_start = fields.Date(
        related="schedule_id.date_start",
        string="Start Date",
        readonly=True,
    )
    date_end = fields.Date(
        related="schedule_id.date_end",
        string="End Date",
        readonly=True,
    )
    generation_mode = fields.Selection(
        [
            ("rotation", "Rotate in sequence"),
            ("weekly", "Weekly pattern"),
        ],
        string="Generation Mode",
        required=True,
        default="rotation",
    )
    allowed_route_ids = fields.Many2many(
        "route.route",
        compute="_compute_allowed_route_ids",
        string="Allowed Routes",
    )
    route_line_ids = fields.One2many(
        "route.schedule.generate.wizard.route",
        "wizard_id",
        string="Routes",
    )
    mon_route_id = fields.Many2one("route.route", string="Monday", ondelete="set null")
    tue_route_id = fields.Many2one("route.route", string="Tuesday", ondelete="set null")
    wed_route_id = fields.Many2one("route.route", string="Wednesday", ondelete="set null")
    thu_route_id = fields.Many2one("route.route", string="Thursday", ondelete="set null")
    fri_route_id = fields.Many2one("route.route", string="Friday", ondelete="set null")
    sat_route_id = fields.Many2one("route.route", string="Saturday", ondelete="set null")
    sun_route_id = fields.Many2one("route.route", string="Sunday", ondelete="set null")

    @api.depends("schedule_id", "schedule_id.employee_id")
    def _compute_allowed_route_ids(self):
        for wizard in self:
            if wizard.schedule_id:
                wizard.allowed_route_ids = (
                    wizard.schedule_id._get_employee_routes_for_schedule()
                )
            else:
                wizard.allowed_route_ids = self.env["route.route"]

    @api.model
    def _default_route_line_ids(self, schedule):
        routes = schedule._get_employee_routes_for_schedule()
        return [
            (0, 0, {"sequence": (index + 1) * 10, "route_id": route.id})
            for index, route in enumerate(routes)
        ]

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        schedule_id = (
            res.get("schedule_id")
            or self.env.context.get("default_schedule_id")
            or self.env.context.get("active_id")
        )
        if schedule_id:
            res.setdefault("schedule_id", schedule_id)
            schedule = self.env["route.schedule"].browse(schedule_id)
            if "route_line_ids" in fields_list and "route_line_ids" not in res:
                res["route_line_ids"] = self._default_route_line_ids(schedule)
        return res

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            schedule_id = vals.get("schedule_id")
            if schedule_id and "route_line_ids" not in vals:
                schedule = self.env["route.schedule"].browse(schedule_id)
                vals["route_line_ids"] = self._default_route_line_ids(schedule)
        return super().create(vals_list)

    def _validate_routes_allowed(self, routes):
        allowed = self.schedule_id._get_employee_routes_for_schedule()
        invalid = routes - allowed
        if invalid:
            raise UserError(
                _(
                    "These routes are not assigned to the sales officer "
                    "or are not validated: %s"
                )
                % ", ".join(invalid.mapped("display_name"))
            )

    def _weekly_route_map(self):
        weekly_map = {}
        routes = self.env["route.route"]
        for field_name, weekday in _WEEKLY_ROUTE_FIELDS:
            route = getattr(self, field_name)
            if route:
                routes |= route
                weekly_map[weekday] = route
        self._validate_routes_allowed(routes)
        return weekly_map

    def action_generate(self):
        self.ensure_one()
        if self.generation_mode == "rotation":
            ordered_routes = self.route_line_ids.sorted("sequence").mapped("route_id")
            self._validate_routes_allowed(ordered_routes)
            self.schedule_id._apply_schedule_lines(
                "rotation",
                ordered_routes=ordered_routes,
            )
        else:
            self.schedule_id._apply_schedule_lines(
                "weekly",
                weekly_map=self._weekly_route_map(),
            )
        return {"type": "ir.actions.act_window_close"}


class RouteScheduleGenerateWizardRoute(models.TransientModel):
    _name = "route.schedule.generate.wizard.route"
    _description = "Generate Wizard Route Line"
    _order = "sequence, id"

    wizard_id = fields.Many2one(
        "route.schedule.generate.wizard",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)
    route_id = fields.Many2one(
        "route.route",
        string="Route",
        required=True,
        ondelete="cascade",
    )
