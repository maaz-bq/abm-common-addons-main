from odoo import api, models


class SalesDesignationZoneMixin(models.AbstractModel):
    """Reusable mixin applied to every zone model that owns a sales
    designation field (GM, AGM, DSM, RSM, ASM, SO).

    Concrete zone models declare:

        _DESIGNATION_FIELD = '<field_name>'   # e.g. 'rsm_employee_id'
        _DESIGNATION_ROLE  = '<role_key>'     # e.g. 'rsm'

    The mixin transparently maintains the
    ``sales.designation.assignment`` history table whenever the
    designation field is created or modified.
    """

    _name = "sales.designation.zone.mixin"
    _description = "Sales Designation Zone Mixin"

    _DESIGNATION_FIELD = None
    _DESIGNATION_ROLE = None

    # Mapping from the zone model name to the matching reverse-direction
    # M2M field defined on hr.employee. Used when invalidating cached
    # employee-side compute values after a designation change.
    _ZONE_TO_EMPLOYEE_M2M = {
        "res.country": "sale_country_ids",
        "sale.cluster": "sale_cluster_ids",
        "sale.division": "sale_division_ids",
        "sale.region": "sale_region_ids",
        "sale.area": "sale_area_ids",
        "sale.territory": "sale_territory_ids",
    }

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if self._DESIGNATION_FIELD and self._DESIGNATION_ROLE:
            records._sync_designation_history({})
        return records

    def write(self, vals):
        old_map = {}
        track = (
            self._DESIGNATION_FIELD
            and self._DESIGNATION_ROLE
            and self._DESIGNATION_FIELD in vals
        )
        if track:
            old_map = {
                rec.id: (
                    rec[self._DESIGNATION_FIELD].id
                    if rec[self._DESIGNATION_FIELD]
                    else False
                )
                for rec in self
            }
        res = super().write(vals)
        if track:
            self._sync_designation_history(old_map)
        return res

    def _sync_designation_history(self, old_employee_ids):
        if not (self._DESIGNATION_FIELD and self._DESIGNATION_ROLE):
            return
        Assign = self.env["sales.designation.assignment"]
        Assign._sync_zone_assignment(
            self,
            self._DESIGNATION_FIELD,
            self._DESIGNATION_ROLE,
            old_employee_ids or {},
        )
        # The reverse-direction fields on hr.employee
        # (``sale_<level>_ids`` and ``has_sale_zone_assignment``) are
        # non-stored compute fields without an ``@api.depends`` chain
        # reachable from this side. After a designation change we must
        # invalidate their cache for both the previously-assigned and
        # newly-assigned employees, otherwise the next read returns a
        # stale (often empty) cached result.
        affected_emp_ids = set()
        for rec in self:
            new_emp = rec[self._DESIGNATION_FIELD]
            if new_emp:
                affected_emp_ids.add(new_emp.id)
        for old_id in (old_employee_ids or {}).values():
            if old_id:
                affected_emp_ids.add(old_id)
        if affected_emp_ids:
            fields_to_invalidate = ["has_sale_zone_assignment"]
            m2m_field = self._ZONE_TO_EMPLOYEE_M2M.get(self._name)
            if m2m_field:
                fields_to_invalidate.append(m2m_field)
            self.env["hr.employee"].invalidate_cache(
                fnames=fields_to_invalidate,
                ids=list(affected_emp_ids),
            )
