# -*- coding: utf-8 -*-
"""Direct tests for the ``sales.designation.assignment`` model.

The auto-sync layer (see ``test_assignment_history_sync``) goes through
the zone-side write hooks. The tests below exercise the assignment
model directly: its computed fields, its constraints, its ``name_get``
and the ``action_open_zone`` smart button. We deliberately bypass the
zone-side ``api.constrains`` guards by passing ``zone_model`` /
``zone_res_id`` explicitly.
"""
from datetime import date, timedelta

from odoo.exceptions import ValidationError

from .common import SalesDesignationCommon


class TestSalesDesignationAssignmentModel(SalesDesignationCommon):

    def _make_assignment(self, **overrides):
        vals = {
            "employee_id": self.emp_rsm.id,
            "designation": "rsm",
            "zone_model": "sale.region",
            "zone_res_id": self.region.id,
        }
        vals.update(overrides)
        return self.Assignment.sudo().create(vals)

    # --- is_current -----------------------------------------------

    def test_is_current_true_when_no_end_date(self):
        rec = self._make_assignment()
        self.assertTrue(rec.is_current)
        self.assertFalse(rec.date_to)

    def test_is_current_false_when_closed(self):
        rec = self._make_assignment(date_to=date.today())
        self.assertFalse(rec.is_current)

    def test_is_current_recomputes_on_close(self):
        rec = self._make_assignment()
        self.assertTrue(rec.is_current)
        rec.date_to = date.today()
        self.assertFalse(rec.is_current)

    # --- zone_display ---------------------------------------------

    def test_zone_display_renders_zone_display_name(self):
        rec = self._make_assignment()
        self.assertEqual(rec.zone_display, self.region.display_name)

    def test_zone_display_falls_back_when_zone_missing(self):
        """``zone_res_id`` is a plain Integer (no FK), so a stale row
        is possible if the zone was deleted by raw SQL. The compute
        method must degrade gracefully and not raise."""
        rec = self._make_assignment()
        rec.sudo().write({"zone_res_id": 9_999_999})
        rec._compute_zone_display()
        self.assertFalse(rec.zone_display)

    # --- name_get -------------------------------------------------

    def test_name_get_includes_role_employee_and_zone(self):
        rec = self._make_assignment()
        text = rec.name_get()[0][1]
        self.assertIn("RSM", text)
        self.assertIn(self.emp_rsm.name, text)
        self.assertIn(self.region.display_name, text)

    # --- single open assignment per zone --------------------------

    def test_two_open_assignments_on_same_zone_is_rejected(self):
        self._make_assignment()
        with self.assertRaises(ValidationError):
            self._make_assignment(
                employee_id=self._spare_rsm().id,
            )

    def test_two_assignments_on_same_zone_is_ok_when_first_is_closed(self):
        first = self._make_assignment(
            date_from=date.today() - timedelta(days=10),
        )
        first.date_to = date.today() - timedelta(days=1)
        second = self._make_assignment(employee_id=self._spare_rsm().id)
        self.assertTrue(second.is_current)
        self.assertFalse(first.is_current)

    def test_open_assignments_on_different_zones_are_independent(self):
        self._make_assignment()
        other_region = self.Region.create({
            "name": "Other Region %s" % self.suffix,
            "country_id": self.country.id,
            "sale_cluster_id": self.cluster.id,
            "sale_division_id": self.division.id,
        })
        # No exception expected: a different zone gets its own slot.
        self._make_assignment(zone_res_id=other_region.id)

    # --- date range -----------------------------------------------

    def test_date_to_before_date_from_is_rejected(self):
        with self.assertRaises(ValidationError):
            self._make_assignment(
                date_from=date(2024, 6, 15),
                date_to=date(2024, 6, 1),
            )

    def test_equal_from_to_dates_are_allowed(self):
        rec = self._make_assignment(
            date_from=date(2024, 6, 15),
            date_to=date(2024, 6, 15),
        )
        self.assertEqual(rec.date_from, rec.date_to)

    # --- company propagation --------------------------------------

    def test_company_id_is_taken_from_employee(self):
        rec = self._make_assignment()
        self.assertEqual(rec.company_id, self.emp_rsm.company_id)

    # --- action_open_zone -----------------------------------------

    def test_action_open_zone_returns_act_window_for_target(self):
        rec = self._make_assignment()
        action = rec.action_open_zone()
        self.assertEqual(action["type"], "ir.actions.act_window")
        self.assertEqual(action["res_model"], "sale.region")
        self.assertEqual(action["res_id"], self.region.id)
        self.assertEqual(action["view_mode"], "form")

    # --- helpers --------------------------------------------------

    def _spare_rsm(self):
        return self.Employee.create({
            "name": "Spare RSM %s" % self.suffix,
            "job_id": self.job_rsm.id,
        })
