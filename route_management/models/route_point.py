from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class RoutePoint(models.Model):
    _name = "route.point"
    _description = "Route Point"
    _order = "sequence, id"

    route_id = fields.Many2one(
        "route.route",
        string="Route",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(string="Sequence", default=10, index=True)
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        required=True,
        ondelete="restrict",
        index=True,
    )
    partner_code = fields.Char(
        string="Dealer Code",
        related="partner_id.partner_code",
        store=True,
        readonly=True,
    )
    customer_latitude = fields.Float(
        string="Customer Latitude",
        related="partner_id.customer_latitude",
        digits=(16, 7),
        store=True,
        readonly=True,
    )
    customer_longitude = fields.Float(
        string="Customer Longitude",
        related="partner_id.customer_longitude",
        digits=(16, 7),
        store=True,
        readonly=True,
    )
    distance_km = fields.Float(
        string="Distance (km)",
        compute="_compute_distance_km",
        digits=(16, 3),
        store=True,
    )
    company_id = fields.Many2one(
        related="route_id.company_id",
        store=True,
        readonly=True,
    )

    _sql_constraints = [
        (
            "route_partner_uniq",
            "unique(route_id, partner_id)",
            "The same customer cannot be added twice on a route.",
        ),
        (
            "partner_single_route_uniq",
            "unique(partner_id)",
            "A customer can only belong to one route.",
        ),
    ]

    @api.constrains("partner_id")
    def _check_partner_single_route(self):
        for rec in self:
            if not rec.partner_id:
                continue
            other = self.search([
                ("partner_id", "=", rec.partner_id.id),
                ("id", "!=", rec.id),
            ], limit=1)
            if other:
                raise ValidationError(
                    _(
                        "Customer %(customer)s is already on route %(route)s. "
                        "Remove them from that route before adding them here."
                    )
                    % {
                        "customer": rec.partner_id.display_name,
                        "route": other.route_id.display_name,
                    }
                )

    def write(self, vals):
        if "partner_id" in vals:
            changed = self.filtered(lambda rec: rec.partner_id.id != vals["partner_id"])
            if changed:
                raise UserError(
                    _(
                        "The customer of an existing route point cannot be changed. "
                        "Delete the line and use Add Customers instead."
                    )
                )
        return super().write(vals)

    @api.depends(
        "route_id.start_latitude",
        "route_id.start_longitude",
        "customer_latitude",
        "customer_longitude",
    )
    def _compute_distance_km(self):
        Route = self.env["route.route"]
        for rec in self:
            rec.distance_km = Route.haversine_km(
                rec.route_id.start_latitude,
                rec.route_id.start_longitude,
                rec.customer_latitude,
                rec.customer_longitude,
            )
