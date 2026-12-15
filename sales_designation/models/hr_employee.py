from odoo import api, fields, models

from .sales_designation_assignment import SALES_DESIGNATION_SELECTION


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    current_designation = fields.Selection(
        SALES_DESIGNATION_SELECTION,
        string="Sales Designation",
        compute="_compute_current_designation",
        store=True,
        readonly=True,
        help="Role currently held by this employee, derived from the "
             "open sales.designation.assignment record(s).",
    )

    sale_country_ids = fields.Many2many(
        "res.country",
        string="Countries (GM)",
        compute="_compute_sale_zone_assignments",
        search="_search_sale_country_ids",
    )
    sale_cluster_ids = fields.Many2many(
        "sale.cluster",
        string="Clusters (AGM)",
        compute="_compute_sale_zone_assignments",
        search="_search_sale_cluster_ids",
    )
    sale_division_ids = fields.Many2many(
        "sale.division",
        string="Sales Divisions (DSM)",
        compute="_compute_sale_zone_assignments",
        search="_search_sale_division_ids",
    )
    sale_region_ids = fields.Many2many(
        "sale.region",
        string="Sales Regions (RSM)",
        compute="_compute_sale_zone_assignments",
        search="_search_sale_region_ids",
    )
    sale_area_ids = fields.Many2many(
        "sale.area",
        string="Sales Areas (ASM)",
        compute="_compute_sale_zone_assignments",
        search="_search_sale_area_ids",
    )
    sale_territory_ids = fields.Many2many(
        "sale.territory",
        string="Sales Territories (SO)",
        compute="_compute_sale_zone_assignments",
        search="_search_sale_territory_ids",
    )

    has_sale_zone_assignment = fields.Boolean(
        string="Has Sales Zone Assignment",
        compute="_compute_sale_zone_assignments",
        search="_search_has_sale_zone_assignment",
    )

    assignment_history_ids = fields.One2many(
        "sales.designation.assignment",
        "employee_id",
        string="Sales Assignment History",
    )
    assignment_count = fields.Integer(
        string="Sales Assignments",
        compute="_compute_assignment_count",
    )
    current_assignment_count = fields.Integer(
        string="Current Sales Assignments",
        compute="_compute_assignment_count",
    )

    def _compute_sale_zone_assignments(self):
        Country = self.env["res.country"]
        Cluster = self.env["sale.cluster"]
        Division = self.env["sale.division"]
        Region = self.env["sale.region"]
        Area = self.env["sale.area"]
        Territory = self.env["sale.territory"]
        for emp in self:
            countries = Country.search([("gm_employee_id", "=", emp.id)])
            clusters = Cluster.search([("agm_employee_id", "=", emp.id)])
            divisions = Division.search([("dsm_employee_id", "=", emp.id)])
            regions = Region.search([("rsm_employee_id", "=", emp.id)])
            areas = Area.search([("asm_employee_id", "=", emp.id)])
            territories = Territory.search([("so_employee_id", "=", emp.id)])
            emp.sale_country_ids = countries
            emp.sale_cluster_ids = clusters
            emp.sale_division_ids = divisions
            emp.sale_region_ids = regions
            emp.sale_area_ids = areas
            emp.sale_territory_ids = territories
            emp.has_sale_zone_assignment = bool(
                countries or clusters or divisions or regions or areas or territories
            )

    @api.depends("assignment_history_ids", "assignment_history_ids.is_current")
    def _compute_assignment_count(self):
        for emp in self:
            emp.assignment_count = len(emp.assignment_history_ids)
            emp.current_assignment_count = len(
                emp.assignment_history_ids.filtered(lambda a: a.is_current)
            )

    @api.depends(
        "assignment_history_ids.is_current",
        "assignment_history_ids.designation",
        "assignment_history_ids.date_from",
    )
    def _compute_current_designation(self):
        for emp in self:
            current = emp.assignment_history_ids.filtered("is_current").sorted(
                key=lambda a: (a.date_from or fields.Date.today(), a.id),
                reverse=True,
            )[:1]
            emp.current_designation = current.designation if current else False

    @staticmethod
    def _zone_search_domain(operator, value):
        """Translate a search leaf on the M2M field into a domain
        usable on the source zone model. Returns ``None`` for the
        bool-only case ("has any" / "has none"), which the caller
        handles separately.
        """
        if isinstance(value, bool):
            return None
        if operator in ("=", "!=", "in", "not in") and (
            isinstance(value, int)
            or (isinstance(value, (list, tuple)) and all(isinstance(v, int) for v in value))
        ):
            return [("id", operator, value)]
        return [("name", operator, value)]

    def _search_via_zone(self, zone_model, zone_field, operator, value):
        """Common pattern: find zones matching the criterion, return
        a domain on hr.employee.id pointing to the listed assignees.
        """
        Zone = self.env[zone_model]
        domain = self._zone_search_domain(operator, value)
        if domain is None:
            assigned_ids = Zone.search([(zone_field, "!=", False)]).mapped(zone_field).ids
            if (operator == "=" and value) or (operator == "!=" and not value):
                return [("id", "in", assigned_ids)]
            return [("id", "not in", assigned_ids)]
        emp_ids = Zone.search(domain).mapped(zone_field).ids
        return [("id", "in", emp_ids)]

    def _search_sale_country_ids(self, operator, value):
        return self._search_via_zone("res.country", "gm_employee_id", operator, value)

    def _search_sale_cluster_ids(self, operator, value):
        return self._search_via_zone("sale.cluster", "agm_employee_id", operator, value)

    def _search_sale_division_ids(self, operator, value):
        return self._search_via_zone("sale.division", "dsm_employee_id", operator, value)

    def _search_sale_region_ids(self, operator, value):
        return self._search_via_zone("sale.region", "rsm_employee_id", operator, value)

    def _search_sale_area_ids(self, operator, value):
        return self._search_via_zone("sale.area", "asm_employee_id", operator, value)

    def _search_sale_territory_ids(self, operator, value):
        return self._search_via_zone("sale.territory", "so_employee_id", operator, value)

    def _search_has_sale_zone_assignment(self, operator, value):
        emp_ids = set()
        for zone_model, zone_field in (
            ("res.country", "gm_employee_id"),
            ("sale.cluster", "agm_employee_id"),
            ("sale.division", "dsm_employee_id"),
            ("sale.region", "rsm_employee_id"),
            ("sale.area", "asm_employee_id"),
            ("sale.territory", "so_employee_id"),
        ):
            zones = self.env[zone_model].search([(zone_field, "!=", False)])
            emp_ids.update(zones.mapped(zone_field).ids)
        if (operator == "=" and value) or (operator == "!=" and not value):
            return [("id", "in", list(emp_ids))]
        return [("id", "not in", list(emp_ids))]

    def action_view_assignment_history(self):
        self.ensure_one()
        return {
            "name": "Assignment History",
            "type": "ir.actions.act_window",
            "res_model": "sales.designation.assignment",
            "view_mode": "tree,form",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id, "search_default_group_designation": 1},
        }
