from math import atan2, cos, radians, sin, sqrt

from lxml import etree

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class Route(models.Model):
    _name = "route.route"
    _description = "Route"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name asc"

    name = fields.Char(string="Name", required=True, tracking=True)
    active = fields.Boolean(default=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("validated", "Validated"),
        ],
        string="Status",
        default="draft",
        required=True,
        copy=False,
        tracking=True,
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )

    # While validated, only start coords, points, state/chatter/archive stay writable.
    _EDITABLE_WHILE_VALIDATED = {
        "state",
        "start_latitude",
        "start_longitude",
        "point_ids",
        "employee_ids",
        "active",
        "message_follower_ids",
        "message_ids",
        "message_main_attachment_id",
        "activity_ids",
    }

    sale_territory_id = fields.Many2one(
        "sale.territory",
        string="Sales Territory",
        tracking=True,
        index=True,
        ondelete="restrict",
        help="Use Select Sales Territory to pick a territory. "
             "Required before the route can be validated.",
    )
    sale_area_id = fields.Many2one(
        "sale.area",
        string="Sales Area",
        related="sale_territory_id.sale_area_id",
        store=True,
        readonly=True,
        index=True,
    )
    sale_region_id = fields.Many2one(
        "sale.region",
        string="Sales Region",
        related="sale_territory_id.sale_region_id",
        store=True,
        readonly=True,
        index=True,
    )
    sale_division_id = fields.Many2one(
        "sale.division",
        string="Sales Division",
        related="sale_territory_id.sale_division_id",
        store=True,
        readonly=True,
        index=True,
    )
    sale_cluster_id = fields.Many2one(
        "sale.cluster",
        string="Cluster",
        related="sale_territory_id.sale_cluster_id",
        store=True,
        readonly=True,
        index=True,
    )
    country_id = fields.Many2one(
        "res.country",
        string="Country",
        related="sale_territory_id.country_id",
        store=True,
        readonly=True,
        index=True,
    )

    start_latitude = fields.Float(
        string="Route Start Lat",
        digits=(16, 7),
        tracking=True,
    )
    start_longitude = fields.Float(
        string="Route Start Long",
        digits=(16, 7),
        tracking=True,
    )

    point_ids = fields.One2many(
        "route.point",
        "route_id",
        string="Route Points",
        copy=True,
    )
    point_count = fields.Integer(
        string="Customers",
        compute="_compute_point_count",
    )

    employee_ids = fields.Many2many(
        "hr.employee",
        "route_route_hr_employee_rel",
        "route_id",
        "employee_id",
        string="Sales Officers",
        help="Sales officers assigned to this route.",
    )

    allowed_territory_ids = fields.Many2many(
        "sale.territory",
        compute="_compute_allowed_zones",
    )

    @api.depends("point_ids")
    def _compute_point_count(self):
        for rec in self:
            rec.point_count = len(rec.point_ids)

    def _compute_allowed_zones(self):
        allowed = self._get_allowed_zones()
        for rec in self:
            if allowed.get("unrestricted"):
                # Empty means "no domain restriction" in the form (see fields_view_get).
                rec.allowed_territory_ids = self.env["sale.territory"].browse()
            else:
                rec.allowed_territory_ids = allowed["territory"]

    @api.model
    def _current_employee(self):
        return self.env.user.employee_id

    @api.model
    def _user_is_unrestricted(self):
        user = self.env.user
        if user._is_superuser():
            return True
        emp = self._current_employee()
        if emp and self._employee_has_parent_zone_assignment(emp):
            # Zone managers stay scoped even with Settings / Route Admin
            # access or an SO assignment on another territory.
            return False
        if user.has_group("base.group_system"):
            return True
        admin_xmlid = "route_management.group_route_management_admin"
        return bool(
            self.env.ref(admin_xmlid, raise_if_not_found=False)
            and user.has_group(admin_xmlid)
        )

    @api.model
    def _employee_has_parent_zone_assignment(self, employee):
        return bool(
            employee.sale_country_ids
            or employee.sale_cluster_ids
            or employee.sale_division_ids
            or employee.sale_region_ids
            or employee.sale_area_ids
        )

    @api.model
    def _get_allowed_zones(self):
        """Zones the current user may pick, plus descendants of assigned zones.

        Parent levels of an assigned zone are included so related territory
        ancestors remain coherent, but sibling zones at those levels are not.
        """
        Country = self.env["res.country"]
        Cluster = self.env["sale.cluster"]
        Division = self.env["sale.division"]
        Region = self.env["sale.region"]
        Area = self.env["sale.area"]
        Territory = self.env["sale.territory"]

        if self._user_is_unrestricted():
            return {
                "unrestricted": True,
                "can_create": True,
                "country": Country.browse(),
                "cluster": Cluster.browse(),
                "division": Division.browse(),
                "region": Region.browse(),
                "area": Area.browse(),
                "territory": Territory.browse(),
            }

        # Zone ACLs are Inventory-based; resolve scope with sudo so users who
        # can open routes still get a correct allowed ID list. Enforcement
        # remains on create/write constraints.
        Country = Country.sudo()
        Cluster = Cluster.sudo()
        Division = Division.sudo()
        Region = Region.sudo()
        Area = Area.sudo()
        Territory = Territory.sudo()

        emp = self._current_employee()
        empty = Country.browse()
        if not emp:
            return {
                "unrestricted": False,
                "can_create": False,
                "country": empty,
                "cluster": Cluster.browse(),
                "division": Division.browse(),
                "region": Region.browse(),
                "area": Area.browse(),
                "territory": Territory.browse(),
            }

        countries = emp.sudo().sale_country_ids
        clusters = emp.sudo().sale_cluster_ids
        divisions = emp.sudo().sale_division_ids
        regions = emp.sudo().sale_region_ids
        areas = emp.sudo().sale_area_ids
        can_create = bool(countries or clusters or divisions or regions or areas)

        if countries:
            clusters |= Cluster.search([("country_id", "in", countries.ids)])
        if clusters:
            divisions |= Division.search([("sale_cluster_id", "in", clusters.ids)])
        if divisions:
            regions |= Region.search([("sale_division_id", "in", divisions.ids)])
        if regions:
            areas |= Area.search([("sale_region_id", "in", regions.ids)])

        territories = Territory.browse()
        if areas:
            territories |= Territory.search([("sale_area_id", "in", areas.ids)])
        if regions:
            territories |= Territory.search([("sale_region_id", "in", regions.ids)])
        if divisions:
            territories |= Territory.search([("sale_division_id", "in", divisions.ids)])
        if clusters:
            territories |= Territory.search([("sale_cluster_id", "in", clusters.ids)])
        if countries:
            territories |= Territory.search([("country_id", "in", countries.ids)])

        areas |= territories.mapped("sale_area_id")
        regions |= areas.mapped("sale_region_id")
        divisions |= regions.mapped("sale_division_id")
        clusters |= divisions.mapped("sale_cluster_id")
        countries |= clusters.mapped("country_id")

        return {
            "unrestricted": False,
            "can_create": can_create,
            "country": countries,
            "cluster": clusters,
            "division": divisions,
            "region": regions,
            "area": areas,
            "territory": territories,
        }

    @api.model
    def _get_territory_picker_domain(self):
        """Domain for the sales territory picker (form field and dialog)."""
        allowed = self._get_allowed_zones()
        if allowed.get("unrestricted"):
            return []
        return [("id", "in", allowed["territory"].ids or [0])]

    @api.model
    def get_territory_picker_domain(self):
        """RPC helper for the web client territory SelectCreateDialog."""
        return self._get_territory_picker_domain()

    @api.model
    def _get_sales_officer_picker_domain(self):
        """Domain for sales officer pickers on route schedules."""
        base = [("current_designation", "=", "so")]
        allowed = self._get_allowed_zones()
        if allowed.get("unrestricted"):
            return base
        territory_ids = allowed["territory"].ids
        return base + [("sale_territory_ids", "in", territory_ids or [0])]

    @api.model
    def get_sales_officer_picker_domain(self):
        """RPC helper for the web client sales officer picker."""
        return self._get_sales_officer_picker_domain()

    @api.model
    def _check_sales_officers_in_allowed_zone(self, employees):
        allowed = self._get_allowed_zones()
        if allowed.get("unrestricted"):
            return
        allowed_territories = allowed["territory"]
        for employee in employees.sudo():
            if not employee:
                continue
            if employee.sale_territory_ids & allowed_territories:
                continue
            raise ValidationError(
                _(
                    "Sales officer %s is not assigned to a sales territory "
                    "within your zone."
                )
                % employee.display_name
            )

    @api.model
    def fields_view_get(self, view_id=None, view_type="form", toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu,
        )
        if view_type != "form":
            return res
        domain = self._get_territory_picker_domain()
        if not domain:
            domain_str = "[]"
        else:
            domain_str = str(domain)
        doc = etree.XML(res["arch"])
        for node in doc.xpath("//field[@name='sale_territory_id']"):
            node.set("domain", domain_str)
        res["arch"] = etree.tostring(doc, encoding="unicode")
        return res

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        allowed = self._get_allowed_zones()
        if allowed.get("unrestricted"):
            return res
        if "sale_territory_id" in fields_list and allowed["territory"]:
            if len(allowed["territory"]) == 1:
                res["sale_territory_id"] = allowed["territory"].id
        return res

    @api.constrains("sale_territory_id")
    def _check_zone_allowed(self):
        allowed = self._get_allowed_zones()
        if allowed["unrestricted"]:
            return
        for rec in self:
            if rec.sale_territory_id and rec.sale_territory_id not in allowed["territory"]:
                raise ValidationError(
                    _("You cannot select a sales territory outside your assigned zones.")
                )

    @api.constrains("employee_ids", "sale_territory_id", "state")
    def _check_employee_assignment(self):
        for rec in self:
            if rec.employee_ids and rec.state != "validated":
                raise ValidationError(
                    _(
                        "Sales officers can only be assigned after %s is validated."
                    )
                    % rec.display_name
                )
            if not rec.sale_territory_id:
                continue
            extra = rec.employee_ids.filtered(
                lambda emp, territory=rec.sale_territory_id: emp.sale_territory_ids
                and territory not in emp.sale_territory_ids
            )
            if extra:
                raise ValidationError(
                    _(
                        "Sales officers on a route must be assigned to that "
                        "route's sales territory."
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        allowed = self._get_allowed_zones()
        if not allowed["unrestricted"] and not allowed["can_create"]:
            raise UserError(
                _(
                    "Only users assigned to a sales zone above Sales Territory "
                    "(Area, Region, Division, Cluster or Country) can create routes."
                )
            )
        for vals in vals_list:
            if not allowed["unrestricted"]:
                territory_id = vals.get("sale_territory_id")
                if territory_id and territory_id not in allowed["territory"].ids:
                    raise ValidationError(
                        _("You cannot select a sales territory outside your assigned zones.")
                    )
        return super().create(vals_list)

    def _ensure_zone_editable(self):
        validated = self.filtered(lambda rec: rec.state == "validated")
        if validated:
            raise UserError(
                _(
                    "%s is validated. Sales zone and other header fields cannot "
                    "be changed. Reset to draft first, or edit only start "
                    "coordinates and customers."
                )
                % ", ".join(validated.mapped("display_name"))
            )

    def write(self, vals):
        if set(vals) - self._EDITABLE_WHILE_VALIDATED:
            self._ensure_zone_editable()
        if "sale_territory_id" in vals:
            allowed = self._get_allowed_zones()
            if not allowed["unrestricted"]:
                territory_id = vals.get("sale_territory_id")
                if territory_id and territory_id not in allowed["territory"].ids:
                    raise ValidationError(
                        _("You cannot select a sales territory outside your assigned zones.")
                    )
        employee_before = {}
        if "employee_ids" in vals:
            employee_before = {
                route.id: set(route.employee_ids.ids) for route in self
            }
        res = super().write(vals)
        if "employee_ids" in vals:
            Log = self.env["route.officer.assignment.log"]
            Employee = self.env["hr.employee"]
            for route in self:
                after = set(route.employee_ids.ids)
                before = employee_before.get(route.id, set())
                for emp_id in after - before:
                    Log.log_for_employee(
                        Employee.browse(emp_id),
                        set(),
                        {route.id},
                    )
                for emp_id in before - after:
                    Log.log_for_employee(
                        Employee.browse(emp_id),
                        {route.id},
                        set(),
                    )
        if vals.get("state") == "draft":
            drafts_with_employees = self.filtered(
                lambda route: route.state == "draft" and route.employee_ids
            )
            if drafts_with_employees:
                drafts_with_employees.with_context(
                    route_assignment_source="system",
                ).write({"employee_ids": [(5, 0, 0)]})
        return res

    @api.model
    def _get_assignable_routes_domain(self, territory_ids):
        """Validated, active routes that may be auto-assigned to a territory SO."""
        return [
            ("sale_territory_id", "in", list(territory_ids)),
            ("state", "=", "validated"),
            ("active", "=", True),
        ]

    def _assign_to_territory_so(self):
        """Assign each route to the SO currently set on its sales territory."""
        for route in self:
            if route.state != "validated" or not route.sale_territory_id:
                continue
            so = route.sale_territory_id.so_employee_id
            if so and so not in route.employee_ids:
                route.with_context(route_assignment_source="route_validate").write(
                    {"employee_ids": [(4, so.id)]}
                )

    def action_validate(self):
        to_validate = self.filtered(lambda rec: rec.state != "validated")
        for rec in to_validate:
            if not rec.sale_territory_id:
                raise UserError(_("Set a sales territory before validating."))
            rec.state = "validated"
        to_validate._assign_to_territory_so()
        return True

    def action_reset_to_draft(self):
        vals = {"state": "draft"}
        if any(rec.employee_ids for rec in self):
            vals["employee_ids"] = [(5, 0, 0)]
        self.with_context(route_assignment_source="system").write(vals)
        return True

    def action_open_select_territory(self):
        """Open the territory picker list (same pattern as Add Customers)."""
        self.ensure_one()
        self._ensure_zone_editable()
        domain = self._get_territory_picker_domain()
        action = {
            "type": "ir.actions.act_window",
            "name": _("Add: Sales Territory"),
            "res_model": "sale.territory",
            "view_mode": "tree",
            "views": [
                (self.env.ref("route_management.view_sale_territory_tree_route_pick").id, "tree")
            ],
            "search_view_id": self.env.ref(
                "route_management.view_sale_territory_search_route_select"
            ).id,
            "target": "new",
            "domain": domain,
            "context": {
                "route_id_for_selection": self.id,
                "create": False,
                "edit": False,
                "delete": False,
            },
        }
        return action

    def action_open_add_customers(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Add Customers"),
            "res_model": "route.add.customers.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_route_id": self.id,
                "default_sale_territory_id": self.sale_territory_id.id,
                "default_partner_ids": [(6, 0, self.point_ids.mapped("partner_id").ids)],
            },
        }

    def action_sort_points_by_distance(self):
        for route in self:
            points = route.point_ids
            ordered = points.sorted(key=lambda p: (p.distance_km is False, p.distance_km or 0.0, p.id))
            seq = 10
            for point in ordered:
                point.sequence = seq
                seq += 10
        return True

    def _add_partners_as_points(self, partners):
        """Create route points for partners not yet on this route."""
        self.ensure_one()
        partners = partners.exists()
        if not partners:
            return self.env["route.point"]
        existing = set(self.point_ids.mapped("partner_id").ids)
        new_partners = partners.filtered(lambda p: p.id not in existing)
        if not new_partners:
            return self.env["route.point"]

        conflicts = new_partners.filtered(
            lambda p, route=self: p.route_id and p.route_id != route
        )
        if conflicts:
            raise ValidationError(
                _(
                    "These customers are already on another route: %(customers)s "
                    "(route(s): %(routes)s)."
                )
                % {
                    "customers": ", ".join(conflicts.mapped("display_name")),
                    "routes": ", ".join(conflicts.mapped("route_id.display_name")),
                }
            )

        def _distance(partner):
            dist = self.haversine_km(
                self.start_latitude,
                self.start_longitude,
                partner.customer_latitude,
                partner.customer_longitude,
            )
            if dist is False:
                return (1, 0.0, partner.id)
            return (0, dist, partner.id)

        ordered = new_partners.sorted(key=_distance)
        sequence = max(self.point_ids.mapped("sequence") or [0])
        vals_list = []
        for partner in ordered:
            sequence += 10
            vals_list.append({
                "route_id": self.id,
                "partner_id": partner.id,
                "sequence": sequence,
            })
        return self.env["route.point"].create(vals_list)

    @api.model
    def haversine_km(self, lat1, lon1, lat2, lon2):
        if not self._has_coords(lat1, lon1) or not self._has_coords(lat2, lon2):
            return False
        radius = 6371.0
        dlat = radians(lat2 - lat1)
        dlon = radians(lon2 - lon1)
        a = (
            sin(dlat / 2) ** 2
            + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
        )
        return radius * 2 * atan2(sqrt(a), sqrt(1 - a))

    @api.model
    def _has_coords(self, lat, lon):
        if lat is False or lon is False or lat is None or lon is None:
            return False
        if lat == 0.0 and lon == 0.0:
            return False
        return True
