from odoo import _, api, fields, models


class RouteOfficerAssignmentLog(models.Model):
    _name = "route.officer.assignment.log"
    _description = "Route Officer Assignment History"
    _order = "date desc, id desc"

    employee_id = fields.Many2one(
        "hr.employee",
        string="Sales Officer",
        required=True,
        ondelete="cascade",
        index=True,
    )
    route_id = fields.Many2one(
        "route.route",
        string="Route",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sale_territory_id = fields.Many2one(
        "sale.territory",
        string="Sales Territory",
        related="route_id.sale_territory_id",
        store=True,
        readonly=True,
    )
    action = fields.Selection(
        [
            ("assign", "Assigned"),
            ("unassign", "Removed"),
        ],
        string="Action",
        required=True,
        index=True,
    )
    source = fields.Selection(
        [
            ("manual", "Manual"),
            ("territory_sync", "Territory SO"),
            ("route_validate", "Route Validation"),
            ("system", "System"),
        ],
        string="Source",
        required=True,
        default="manual",
        index=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Changed By",
        required=True,
        default=lambda self: self.env.user,
        index=True,
    )
    date = fields.Datetime(
        string="Date",
        required=True,
        default=fields.Datetime.now,
        index=True,
    )

    @api.model
    def _assignment_source_from_context(self):
        return self.env.context.get("route_assignment_source") or "manual"

    @api.model
    def log_for_employee(self, employee, before_route_ids, after_route_ids):
        if self.env.context.get("skip_route_assignment_log"):
            return
        if not employee:
            return
        before = set(before_route_ids or [])
        after = set(after_route_ids or [])
        added = after - before
        removed = before - after
        if not added and not removed:
            return
        source = self._assignment_source_from_context()
        user = self.env.user
        Log = self.sudo()
        for route_id in added:
            Log.create({
                "employee_id": employee.id,
                "route_id": route_id,
                "action": "assign",
                "source": source,
                "user_id": user.id,
            })
        for route_id in removed:
            Log.create({
                "employee_id": employee.id,
                "route_id": route_id,
                "action": "unassign",
                "source": source,
                "user_id": user.id,
            })
