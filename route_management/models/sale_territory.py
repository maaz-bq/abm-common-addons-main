from odoo import _, api, models
from odoo.exceptions import UserError, ValidationError


class SaleTerritory(models.Model):
    _inherit = "sale.territory"

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.filtered("so_employee_id")._sync_so_route_assignments({})
        return records

    def write(self, vals):
        old_so_map = {}
        if "so_employee_id" in vals:
            old_so_map = {
                rec.id: rec.so_employee_id.id if rec.so_employee_id else False
                for rec in self
            }
        res = super().write(vals)
        if "so_employee_id" in vals:
            self._sync_so_route_assignments(old_so_map)
        return res

    def _sync_so_route_assignments(self, old_so_map):
        """Keep validated routes in sync when the territory SO changes."""
        Route = self.env["route.route"]
        Employee = self.env["hr.employee"]
        for territory in self:
            old_so = Employee.browse(old_so_map.get(territory.id) or False).exists()
            new_so = territory.so_employee_id
            if old_so == new_so:
                continue

            all_territory_routes = Route.search([
                ("sale_territory_id", "=", territory.id),
            ])
            validated_routes = Route.search(
                Route._get_assignable_routes_domain(territory.ids)
            )
            draft_routes = all_territory_routes.filtered(
                lambda route: route.state != "validated" and route.employee_ids
            )
            sync_ctx = {"route_assignment_source": "territory_sync"}
            if draft_routes:
                draft_routes.with_context(**sync_ctx).write(
                    {"employee_ids": [(5, 0, 0)]}
                )

            if old_so:
                routes_with_old = all_territory_routes.filtered(
                    lambda route, emp=old_so: emp in route.employee_ids
                )
                for route in routes_with_old:
                    route.with_context(**sync_ctx).write(
                        {"employee_ids": [(3, old_so.id)]}
                    )

            if new_so:
                new_so._unlink_draft_route_assignments()
                for route in validated_routes:
                    if new_so not in route.employee_ids:
                        route.with_context(**sync_ctx).write(
                            {"employee_ids": [(4, new_so.id)]}
                        )

    def action_pick_for_route(self):
        """Assign this territory to the route opened from Select Sales Territory."""
        self.ensure_one()
        route_id = self.env.context.get("route_id_for_selection")
        if not route_id:
            raise UserError(_("No route is being edited."))
        route = self.env["route.route"].browse(route_id).exists()
        if not route:
            raise UserError(_("Route not found."))
        route._ensure_zone_editable()
        allowed = route._get_allowed_zones()
        if not allowed.get("unrestricted") and self.id not in allowed["territory"].ids:
            raise ValidationError(
                _("You cannot select a sales territory outside your assigned zones.")
            )
        route.write({"sale_territory_id": self.id})
        return {"type": "ir.actions.act_window_close"}
