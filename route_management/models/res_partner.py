from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = "res.partner"

    customer_latitude = fields.Float(
        string="Customer Latitude",
        digits=(16, 7),
    )
    customer_longitude = fields.Float(
        string="Customer Longitude",
        digits=(16, 7),
    )
    route_point_ids = fields.One2many(
        "route.point",
        "partner_id",
        string="Route Points",
    )
    route_id = fields.Many2one(
        "route.route",
        string="Route",
        compute="_compute_route_id",
        store=True,
        index=True,
        readonly=True,
        help="Route this customer belongs to (at most one).",
    )
    route_add_state = fields.Selection(
        [
            ("pending", "Pending"),
            ("skipped", "Skipped"),
            ("added", "Added to Route"),
        ],
        string="Route Add Status",
        copy=False,
        index=True,
    )
    route_add_proposed_route_id = fields.Many2one(
        "route.route",
        string="Proposed Route",
        copy=False,
        index=True,
    )
    route_add_source_visit_id = fields.Many2one(
        "route.schedule.visit",
        string="Source Visit",
        copy=False,
        ondelete="set null",
    )
    route_add_decision_uid = fields.Many2one(
        "res.users",
        string="Route Add Decision By",
        copy=False,
        readonly=True,
    )
    route_add_decision_date = fields.Datetime(
        string="Route Add Decision On",
        copy=False,
        readonly=True,
    )

    @api.depends("route_point_ids", "route_point_ids.route_id")
    def _compute_route_id(self):
        for partner in self:
            partner.route_id = partner.route_point_ids[:1].route_id

    def _route_management_is_new_mobile_customer(self):
        self.ensure_one()
        if "is_from_mobile" in self._fields and not self.is_from_mobile:
            return False
        if "state" in self._fields:
            return self.state == "draft"
        return bool(getattr(self, "is_from_mobile", False))

    def _check_route_add_manager_access(self):
        if not (
            self.env.user.has_group("route_management.group_route_management_manager")
            or self.env.user.has_group("route_management.group_route_management_admin")
        ):
            raise UserError(
                _("Only route managers or admins can decide route assignment.")
            )

    def _route_add_decision_vals(self):
        return {
            "route_add_decision_uid": self.env.user.id,
            "route_add_decision_date": fields.Datetime.now(),
        }

    def _route_add_set_territory_from_route(self, route):
        territory = route.sale_territory_id
        if not territory:
            return
        vals = {"sale_territory_id": territory.id}
        if "sale_area_id" in self._fields and territory.sale_area_id:
            vals["sale_area_id"] = territory.sale_area_id.id
        if "sale_region_id" in self._fields and territory.sale_region_id:
            vals["sale_region_id"] = territory.sale_region_id.id
        if "sale_division_id" in self._fields and territory.sale_division_id:
            vals["sale_division_id"] = territory.sale_division_id.id
        if "sale_cluster_id" in self._fields and territory.sale_cluster_id:
            vals["sale_cluster_id"] = territory.sale_cluster_id.id
        if "country_id" in self._fields and territory.country_id:
            vals["country_id"] = territory.country_id.id
        self.write(vals)

    def _route_add_apply_coords_from_visit(self, visit):
        if not visit:
            return
        lat = visit.end_latitude
        lon = visit.end_longitude
        if not visit._geocode_has_coords(lat, lon):
            lat = visit.start_latitude
            lon = visit.start_longitude
        if visit._geocode_has_coords(lat, lon):
            self.write({
                "customer_latitude": lat,
                "customer_longitude": lon,
            })

    def _route_add_mark_skipped(self, route=None):
        self.ensure_one()
        if route:
            self._route_add_set_territory_from_route(route)
        self.write({
            "route_add_state": "skipped",
            **self._route_add_decision_vals(),
        })

    def action_route_add_skip(self):
        self._check_route_add_manager_access()
        for partner in self:
            if partner.route_add_state != "pending":
                raise UserError(
                    _("Route assignment can only be skipped while pending.")
                )
            route = partner.route_add_proposed_route_id
            partner._route_add_mark_skipped(route)
        return True

    def action_route_add_confirm(self):
        self._check_route_add_manager_access()
        for partner in self:
            if partner.route_add_state != "pending":
                raise UserError(
                    _("Route assignment can only be confirmed while pending.")
                )
            route = partner.route_add_proposed_route_id
            if not route:
                raise UserError(_("No proposed route is set for this customer."))
            if route.state != "validated":
                raise UserError(
                    _("Only validated routes can receive new customers (%s).")
                    % route.display_name
                )
            visit = partner.route_add_source_visit_id
            partner._route_add_set_territory_from_route(route)
            existing_point = self.env["route.point"].search(
                [("partner_id", "=", partner.id)], limit=1
            )
            if existing_point and existing_point.route_id != route:
                partner._route_add_mark_skipped(route)
                continue
            if existing_point and existing_point.route_id == route:
                partner.write({
                    "route_add_state": "added",
                    **partner._route_add_decision_vals(),
                })
                continue
            partner._route_add_apply_coords_from_visit(visit)
            points = route._add_partners_as_points(partner)
            if visit and visit.route_id == route and points:
                visit.write({"route_point_id": points[0].id})
            partner.write({
                "route_add_state": "added",
                **partner._route_add_decision_vals(),
            })
        return True
