from odoo import _, api, fields, models
from odoo.exceptions import UserError


class RouteAddCustomersWizard(models.TransientModel):
    _name = "route.add.customers.wizard"
    _description = "Add Customers to Route"

    route_id = fields.Many2one(
        "route.route",
        string="Route",
        required=True,
        ondelete="cascade",
        default=lambda self: self.env.context.get("default_route_id")
        or self.env.context.get("active_id"),
    )
    sale_territory_id = fields.Many2one(
        related="route_id.sale_territory_id",
        readonly=True,
    )
    partner_ids = fields.Many2many(
        "res.partner",
        "route_add_customers_wizard_partner_rel",
        "wizard_id",
        "partner_id",
        string="Customers",
        help="Customers already on the route are pre-selected. Confirming adds "
             "newly selected customers without removing customers already on it.",
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        route_id = (
            res.get("route_id")
            or self.env.context.get("default_route_id")
            or self.env.context.get("active_id")
        )
        if route_id and "partner_ids" in fields_list and "partner_ids" not in res:
            route = self.env["route.route"].browse(route_id)
            res["partner_ids"] = [(6, 0, route.point_ids.mapped("partner_id").ids)]
        return res

    def action_add(self):
        self.ensure_one()
        if not self.partner_ids:
            raise UserError(_("Select at least one customer."))
        route = self.route_id
        existing = set(route.point_ids.mapped("partner_id").ids)
        new_partners = self.partner_ids.filtered(lambda p: p.id not in existing)
        if not new_partners:
            return {"type": "ir.actions.act_window_close"}

        route._add_partners_as_points(new_partners)
        return {"type": "ir.actions.act_window_close"}
