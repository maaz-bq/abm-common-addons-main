from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


SALES_DESIGNATION_SELECTION = [
    ("gm", "GM"),
    ("agm", "AGM"),
    ("dsm", "DSM"),
    ("rsm", "RSM"),
    ("asm", "ASM"),
    ("so", "SO"),
]


ZONE_MODEL_SELECTION = [
    ("res.country", "Country"),
    ("sale.cluster", "Cluster"),
    ("sale.division", "Division"),
    ("sale.region", "Region"),
    ("sale.area", "Area"),
    ("sale.territory", "Territory"),
]


class SalesDesignationAssignment(models.Model):
    _name = "sales.designation.assignment"
    _description = "Sales Designation Assignment History"
    _order = "date_from desc, id desc"

    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        index=True,
        ondelete="restrict",
    )
    designation = fields.Selection(
        SALES_DESIGNATION_SELECTION,
        string="Designation",
        required=True,
        index=True,
    )

    zone_model = fields.Selection(
        ZONE_MODEL_SELECTION,
        string="Zone Type",
        required=True,
        index=True,
    )
    zone_res_id = fields.Integer(
        string="Zone Record ID",
        required=True,
        index=True,
    )
    zone_display = fields.Char(
        string="Zone",
        compute="_compute_zone_display",
        store=True,
        help="Cached display name of the zone at the time of last refresh.",
    )

    date_from = fields.Date(
        string="From",
        default=fields.Date.context_today,
        required=True,
    )
    date_to = fields.Date(
        string="To",
        help="Empty while this assignment is currently active.",
    )
    is_current = fields.Boolean(
        string="Current",
        compute="_compute_is_current",
        store=True,
        index=True,
    )
    note = fields.Text(string="Note")

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        related="employee_id.company_id",
        store=True,
        readonly=True,
    )

    @api.depends("date_to")
    def _compute_is_current(self):
        for rec in self:
            rec.is_current = not rec.date_to

    @api.depends("zone_model", "zone_res_id")
    def _compute_zone_display(self):
        for rec in self:
            if rec.zone_model and rec.zone_res_id:
                zone = rec.env[rec.zone_model].browse(rec.zone_res_id).exists()
                if zone:
                    rec.zone_display = zone.display_name
                    continue
            rec.zone_display = False

    def name_get(self):
        labels = dict(SALES_DESIGNATION_SELECTION)
        result = []
        for rec in self:
            label = labels.get(rec.designation) or ""
            emp = rec.employee_id.name or ""
            zone = rec.zone_display or ""
            text = ("%s - %s @ %s" % (label, emp, zone)).strip(" -@") or _("Assignment #%s") % rec.id
            result.append((rec.id, text))
        return result

    @api.constrains("zone_model", "zone_res_id", "date_to")
    def _check_single_open_assignment(self):
        for rec in self:
            if rec.date_to:
                continue
            duplicates = self.sudo().search([
                ("id", "!=", rec.id),
                ("zone_model", "=", rec.zone_model),
                ("zone_res_id", "=", rec.zone_res_id),
                ("date_to", "=", False),
            ])
            if duplicates:
                raise ValidationError(_(
                    "Zone already has an active assignment. "
                    "Close the previous one before opening a new one."
                ))

    @api.constrains("date_from", "date_to")
    def _check_date_range(self):
        for rec in self:
            if rec.date_to and rec.date_from and rec.date_to < rec.date_from:
                raise ValidationError(_(
                    "Assignment end date cannot be earlier than its start date."
                ))

    @api.model
    def _sync_zone_assignment(self, zone_records, field_name, role, old_employee_ids):
        """Close prior open assignment(s) and open a new one for each
        zone record whose designation field actually changed.

        :param zone_records: recordset of zone records (e.g. sale.cluster)
        :param field_name:   name of the zone-side employee field
                             (e.g. ``agm_employee_id``)
        :param role:         designation key (e.g. ``'agm'``)
        :param old_employee_ids: dict {zone_id: previous_employee_id_or_False}
        """
        if not zone_records:
            return
        Assign = self.sudo()
        today = fields.Date.context_today(self)
        for rec in zone_records:
            old_id = old_employee_ids.get(rec.id) or False
            new_emp = rec[field_name]
            new_id = new_emp.id if new_emp else False
            if new_id == old_id:
                continue
            open_assigns = Assign.search([
                ("zone_model", "=", rec._name),
                ("zone_res_id", "=", rec.id),
                ("date_to", "=", False),
            ])
            if open_assigns:
                open_assigns.write({"date_to": today})
            if new_id:
                Assign.create({
                    "employee_id": new_id,
                    "designation": role,
                    "zone_model": rec._name,
                    "zone_res_id": rec.id,
                    "date_from": today,
                })

    def action_open_zone(self):
        """Smart-button helper: open the related zone record."""
        self.ensure_one()
        if not (self.zone_model and self.zone_res_id):
            return False
        return {
            "type": "ir.actions.act_window",
            "res_model": self.zone_model,
            "res_id": self.zone_res_id,
            "view_mode": "form",
            "target": "current",
        }
