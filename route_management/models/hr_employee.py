from lxml import etree

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.osv import expression


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    route_ids = fields.Many2many(
        "route.route",
        "route_route_hr_employee_rel",
        "employee_id",
        "route_id",
        string="Routes",
        help="Routes assigned to this sales officer.",
        domain="[('state', '=', 'validated')]",
    )
    route_count = fields.Integer(
        string="Route Count",
        compute="_compute_route_count",
    )
    route_assignment_territory_ids = fields.Many2many(
        "sale.territory",
        compute="_compute_route_assignment_territory_ids",
        string="Assignable Territories (zone)",
        help="Sales territories the current user may assign routes from.",
    )
    route_assignment_log_ids = fields.One2many(
        "route.officer.assignment.log",
        "employee_id",
        string="Route Assignment History",
    )
    route_assignment_log_count = fields.Integer(
        string="Assignment History Count",
        compute="_compute_route_assignment_log_count",
    )

    @api.model
    def _route_assignment_roster_domain(self):
        """Extra domain for Route Assignments by Officer (context-gated)."""
        Route = self.env["route.route"]
        if Route._user_is_unrestricted():
            return [("current_designation", "=", "so")]
        return Route._get_sales_officer_picker_domain()

    @api.model
    def _search(
        self, args, offset=0, limit=None, order=None, count=False, access_rights_uid=None
    ):
        if self.env.context.get("route_assignment_roster"):
            args = expression.AND([list(args or []), self._route_assignment_roster_domain()])
        return super(HrEmployee, self)._search(
            args,
            offset=offset,
            limit=limit,
            order=order,
            count=count,
            access_rights_uid=access_rights_uid,
        )

    def _check_route_assignment_roster_access(self):
        """Enforce roster zone scope on read/write (no global ir.rule on employee)."""
        if not self.env.context.get("route_assignment_roster"):
            return
        Route = self.env["route.route"]
        if Route._user_is_unrestricted():
            return
        if not (
            self.env.user.has_group("route_management.group_route_management_manager")
            or self.env.user.has_group("route_management.group_route_management_admin")
        ):
            return
        visible = self.with_context(route_assignment_roster=True).search(
            [("id", "in", self.ids)]
        )
        if set(self.ids) - set(visible.ids):
            raise AccessError(
                _("You cannot access this sales officer outside your assigned zone.")
            )

    def read(self, fields=None, load="_classic_read"):
        self._check_route_assignment_roster_access()
        return super(HrEmployee, self).read(fields=fields, load=load)

    def write(self, vals):
        if "route_ids" in vals:
            self._check_route_assignment_roster_access()
        route_before = {}
        if "route_ids" in vals:
            route_before = {emp.id: set(emp.route_ids.ids) for emp in self}
        res = super().write(vals)
        if "route_ids" in vals:
            Log = self.env["route.officer.assignment.log"]
            for emp in self:
                Log.log_for_employee(
                    emp,
                    route_before.get(emp.id, set()),
                    set(emp.route_ids.ids),
                )
        return res

    @api.depends("route_ids")
    def _compute_route_count(self):
        for emp in self:
            emp.route_count = len(emp.route_ids)

    @api.depends("route_assignment_log_ids")
    def _compute_route_assignment_log_count(self):
        for emp in self:
            emp.route_assignment_log_count = len(emp.route_assignment_log_ids)

    @api.model
    def _route_assignment_territories_for_user(self):
        allowed = self.env["route.route"]._get_allowed_zones()
        if allowed.get("unrestricted"):
            return self.env["sale.territory"].search([])
        return allowed["territory"]

    def _compute_route_assignment_territory_ids(self):
        territories = self._route_assignment_territories_for_user()
        for emp in self:
            emp.route_assignment_territory_ids = territories

    @api.model
    def fields_view_get(self, view_id=None, view_type="form", toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu,
        )
        if not self.env.context.get("route_assignment_roster"):
            return res
        if view_type not in ("form", "tree"):
            return res
        doc = etree.XML(res["arch"])
        domain = (
            "[('state', '=', 'validated'), ('active', '=', True), "
            "('sale_territory_id', 'in', sale_territory_ids), "
            "('sale_territory_id', 'in', route_assignment_territory_ids)]"
        )
        for node in doc.xpath("//field[@name='route_ids']"):
            node.set("domain", domain)
        res["arch"] = etree.tostring(doc, encoding="unicode")
        return res

    def action_view_route_assignment_history(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Route Assignment History"),
            "res_model": "route.officer.assignment.log",
            "view_mode": "tree",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id},
        }

    def _unlink_draft_route_assignments(self):
        """Remove draft routes from this officer's assignment list."""
        for emp in self:
            draft_routes = emp.route_ids.filtered(lambda route: route.state != "validated")
            if draft_routes:
                emp.write({"route_ids": [(3, route.id) for route in draft_routes]})

    @api.constrains("route_ids")
    def _check_route_assignment(self):
        for emp in self:
            draft = emp.route_ids.filtered(lambda route: route.state != "validated")
            if draft:
                raise ValidationError(
                    _(
                        "Only validated routes can be assigned to %s. "
                        "Validate these routes first: %s"
                    )
                    % (emp.display_name, ", ".join(draft.mapped("display_name")))
                )
            territories = emp.sale_territory_ids
            if not territories:
                continue
            extra = emp.route_ids.filtered(
                lambda route, allowed=territories: route.sale_territory_id
                and route.sale_territory_id not in allowed
            )
            if extra:
                raise ValidationError(
                    _(
                        "Routes assigned to %s must belong to that officer's "
                        "sales territories."
                    )
                    % emp.display_name
                )
            allowed = self.env["route.route"]._get_allowed_zones()
            if allowed.get("unrestricted"):
                continue
            allowed_territories = allowed["territory"]
            out_of_zone = emp.route_ids.filtered(
                lambda route, zones=allowed_territories: route.sale_territory_id
                and route.sale_territory_id not in zones
            )
            if out_of_zone:
                raise ValidationError(
                    _(
                        "You cannot assign routes outside your sales zone: %s"
                    )
                    % ", ".join(out_of_zone.mapped("display_name"))
                )
