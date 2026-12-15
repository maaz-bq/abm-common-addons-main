# -*- coding: utf-8 -*-
"""Tests for the ``hr.employee`` extensions added by this module:

* ``current_designation``      - stored compute derived from the open
                                 ``sales.designation.assignment`` row
* ``sale_<level>_ids``         - reverse-direction computed M2Ms
* ``has_sale_zone_assignment`` - any-zone roll-up
* ``_search_*`` callables backing every searchable computed M2M
* ``assignment_history_ids``   - O2M to the assignment model
* ``assignment_count`` /
  ``current_assignment_count`` - counters for the smart buttons
* ``action_view_assignment_history`` - smart-button helper
"""
from .common import SalesDesignationCommon


class TestHrEmployeeCurrentDesignation(SalesDesignationCommon):

    def test_current_designation_is_empty_without_assignment(self):
        for emp in (
            self.emp_gm, self.emp_agm, self.emp_dsm,
            self.emp_rsm, self.emp_asm, self.emp_so, self.emp_other,
        ):
            self.assertFalse(
                emp.current_designation,
                "Employee %s should have no current_designation before "
                "being assigned to a zone." % emp.name,
            )

    def test_current_designation_set_when_assigned_to_zone(self):
        self.country.gm_employee_id = self.emp_gm
        self.cluster.agm_employee_id = self.emp_agm
        self.territory.so_employee_id = self.emp_so
        self.assertEqual(self.emp_gm.current_designation, "gm")
        self.assertEqual(self.emp_agm.current_designation, "agm")
        self.assertEqual(self.emp_so.current_designation, "so")

    def test_current_designation_clears_when_assignment_closed(self):
        self.region.rsm_employee_id = self.emp_rsm
        self.assertEqual(self.emp_rsm.current_designation, "rsm")
        self.region.rsm_employee_id = False
        self.assertFalse(self.emp_rsm.current_designation)

    def test_current_designation_updates_on_role_change(self):
        """Same employee reassigned across two zone levels should
        reflect the most recent open assignment."""
        emp = self.Employee.create({
            "name": "Mobile %s" % self.suffix,
            "job_id": self.job_other.id,
        })
        self.area.asm_employee_id = emp
        self.assertEqual(emp.current_designation, "asm")
        self.area.asm_employee_id = False
        self.region.rsm_employee_id = emp
        self.assertEqual(emp.current_designation, "rsm")


class TestHrEmployeeZoneCompute(SalesDesignationCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.country.gm_employee_id = cls.emp_gm
        cls.cluster.agm_employee_id = cls.emp_agm
        cls.division.dsm_employee_id = cls.emp_dsm
        cls.region.rsm_employee_id = cls.emp_rsm
        cls.area.asm_employee_id = cls.emp_asm
        cls.territory.so_employee_id = cls.emp_so

    def test_gm_sees_country_in_compute(self):
        self.assertIn(self.country, self.emp_gm.sale_country_ids)
        self.assertTrue(self.emp_gm.has_sale_zone_assignment)

    def test_agm_sees_cluster_in_compute(self):
        self.assertIn(self.cluster, self.emp_agm.sale_cluster_ids)
        self.assertTrue(self.emp_agm.has_sale_zone_assignment)

    def test_dsm_sees_division_in_compute(self):
        self.assertIn(self.division, self.emp_dsm.sale_division_ids)
        self.assertTrue(self.emp_dsm.has_sale_zone_assignment)

    def test_rsm_sees_region_in_compute(self):
        self.assertIn(self.region, self.emp_rsm.sale_region_ids)
        self.assertTrue(self.emp_rsm.has_sale_zone_assignment)

    def test_asm_sees_area_in_compute(self):
        self.assertIn(self.area, self.emp_asm.sale_area_ids)
        self.assertTrue(self.emp_asm.has_sale_zone_assignment)

    def test_so_sees_territory_in_compute(self):
        self.assertIn(self.territory, self.emp_so.sale_territory_ids)
        self.assertTrue(self.emp_so.has_sale_zone_assignment)

    def test_unassigned_employee_has_empty_zones(self):
        self.assertFalse(self.emp_other.sale_country_ids)
        self.assertFalse(self.emp_other.sale_cluster_ids)
        self.assertFalse(self.emp_other.sale_division_ids)
        self.assertFalse(self.emp_other.sale_region_ids)
        self.assertFalse(self.emp_other.sale_area_ids)
        self.assertFalse(self.emp_other.sale_territory_ids)
        self.assertFalse(self.emp_other.has_sale_zone_assignment)


class TestHrEmployeeZoneSearch(SalesDesignationCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.country.gm_employee_id = cls.emp_gm
        cls.cluster.agm_employee_id = cls.emp_agm
        cls.division.dsm_employee_id = cls.emp_dsm
        cls.region.rsm_employee_id = cls.emp_rsm
        cls.area.asm_employee_id = cls.emp_asm
        cls.territory.so_employee_id = cls.emp_so

    # --- search by zone id -----------------------------------------

    def test_search_by_cluster_id(self):
        found = self.Employee.search([
            ("sale_cluster_ids", "=", self.cluster.id),
        ])
        self.assertIn(self.emp_agm, found)
        self.assertNotIn(self.emp_dsm, found)

    def test_search_by_region_id(self):
        found = self.Employee.search([
            ("sale_region_ids", "=", self.region.id),
        ])
        self.assertIn(self.emp_rsm, found)

    def test_search_by_territory_id(self):
        found = self.Employee.search([
            ("sale_territory_ids", "=", self.territory.id),
        ])
        self.assertIn(self.emp_so, found)

    # --- search by zone name ---------------------------------------

    def test_search_by_division_name(self):
        found = self.Employee.search([
            ("sale_division_ids", "ilike", self.division.name),
        ])
        self.assertIn(self.emp_dsm, found)

    # --- search by area in [list] ----------------------------------

    def test_search_by_area_in_list(self):
        found = self.Employee.search([
            ("sale_area_ids", "in", [self.area.id]),
        ])
        self.assertIn(self.emp_asm, found)

    # --- has_sale_zone_assignment search --------------------------

    def test_search_has_assignment_true(self):
        found = self.Employee.search([
            ("has_sale_zone_assignment", "=", True),
        ])
        for emp in (
            self.emp_gm,
            self.emp_agm,
            self.emp_dsm,
            self.emp_rsm,
            self.emp_asm,
            self.emp_so,
        ):
            self.assertIn(emp, found)
        self.assertNotIn(self.emp_other, found)

    def test_search_has_assignment_false(self):
        found = self.Employee.search([
            ("has_sale_zone_assignment", "=", False),
        ])
        self.assertIn(self.emp_other, found)
        for emp in (
            self.emp_gm,
            self.emp_agm,
            self.emp_dsm,
            self.emp_rsm,
            self.emp_asm,
            self.emp_so,
        ):
            self.assertNotIn(emp, found)


class TestHrEmployeeAssignmentHistory(SalesDesignationCommon):

    def test_assignment_history_is_visible_on_employee(self):
        self.region.rsm_employee_id = self.emp_rsm
        self.assertEqual(len(self.emp_rsm.assignment_history_ids), 1)

    def test_assignment_count_increments_with_history(self):
        self.region.rsm_employee_id = self.emp_rsm
        self.assertEqual(self.emp_rsm.assignment_count, 1)
        self.assertEqual(self.emp_rsm.current_assignment_count, 1)

        replacement = self.Employee.create({
            "name": "Successor %s" % self.suffix,
            "job_id": self.job_rsm.id,
        })
        self.region.rsm_employee_id = replacement
        self.emp_rsm.invalidate_cache()
        self.assertEqual(self.emp_rsm.assignment_count, 1)
        self.assertEqual(
            self.emp_rsm.current_assignment_count, 0,
            "After being replaced, the previous holder should have "
            "zero current assignments.",
        )
        self.assertEqual(replacement.current_assignment_count, 1)

    def test_action_view_assignment_history_returns_filtered_action(self):
        self.region.rsm_employee_id = self.emp_rsm
        action = self.emp_rsm.action_view_assignment_history()
        self.assertEqual(action["type"], "ir.actions.act_window")
        self.assertEqual(action["res_model"], "sales.designation.assignment")
        self.assertIn(("employee_id", "=", self.emp_rsm.id), action["domain"])
        self.assertEqual(
            action["context"].get("default_employee_id"),
            self.emp_rsm.id,
        )
