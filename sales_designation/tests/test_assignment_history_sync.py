# -*- coding: utf-8 -*-
"""End-to-end tests for the auto-maintained assignment history.

The ``sales.designation.zone.mixin`` makes every concrete zone model
(``res.country``, ``sale.cluster``, ``sale.division``, ``sale.region``,
``sale.area`` and ``sale.territory``) write to
``sales.designation.assignment`` whenever its designation field is
created or updated. These tests assert that contract for each zone
level and across the full CRUD lifecycle.
"""
from odoo import fields

from .common import SalesDesignationCommon


class TestAssignmentHistorySync(SalesDesignationCommon):

    # --- setup helpers ---------------------------------------------

    def _replacement_employee(self, role_label, job):
        return self.Employee.create({
            "name": "%s Replacement %s" % (role_label, self.suffix),
            "job_id": job.id,
        })

    # --- create-time sync ------------------------------------------

    def test_creating_zone_with_employee_opens_one_assignment(self):
        cluster = self.Cluster.create({
            "name": "Cluster Created %s" % self.suffix,
            "country_id": self.country.id,
            "agm_employee_id": self.emp_agm.id,
        })
        opens = self._open_assignments(cluster)
        self.assertEqual(len(opens), 1)
        opened = opens
        self.assertEqual(opened.employee_id, self.emp_agm)
        self.assertEqual(opened.designation, "agm")
        self.assertEqual(opened.zone_model, "sale.cluster")
        self.assertEqual(opened.zone_res_id, cluster.id)
        self.assertEqual(opened.date_from, fields.Date.context_today(opened))
        self.assertFalse(opened.date_to)
        self.assertTrue(opened.is_current)

    def test_creating_zone_without_employee_creates_no_assignment(self):
        division = self.Division.create({
            "name": "Empty Division %s" % self.suffix,
            "country_id": self.country.id,
            "sale_cluster_id": self.cluster.id,
        })
        self.assertFalse(self._all_assignments(division))

    # --- write-time sync: open a new assignment --------------------

    def test_assigning_employee_opens_assignment(self):
        self.assertFalse(self._all_assignments(self.region))
        self.region.rsm_employee_id = self.emp_rsm
        opens = self._open_assignments(self.region)
        self.assertEqual(len(opens), 1)
        self.assertEqual(opens.employee_id, self.emp_rsm)
        self.assertEqual(opens.designation, "rsm")

    # --- replacement: previous closed, new opened ------------------

    def test_replacing_employee_closes_old_and_opens_new(self):
        self.area.asm_employee_id = self.emp_asm
        replacement = self._replacement_employee("ASM", self.job_asm)

        self.area.asm_employee_id = replacement

        all_assigns = self._all_assignments(self.area)
        self.assertEqual(len(all_assigns), 2)

        closed = all_assigns.filtered(lambda a: a.date_to)
        opened = all_assigns.filtered(lambda a: not a.date_to)
        self.assertEqual(len(closed), 1)
        self.assertEqual(len(opened), 1)
        self.assertEqual(closed.employee_id, self.emp_asm)
        self.assertEqual(opened.employee_id, replacement)
        self.assertFalse(closed.is_current)
        self.assertTrue(opened.is_current)
        self.assertEqual(closed.date_to, fields.Date.context_today(closed))

    # --- vacating: previous closed, no new opened ------------------

    def test_clearing_employee_closes_assignment(self):
        self.territory.so_employee_id = self.emp_so
        opened = self._open_assignments(self.territory)
        self.assertEqual(len(opened), 1)

        self.territory.so_employee_id = False

        opens = self._open_assignments(self.territory)
        self.assertFalse(opens)
        history = self._all_assignments(self.territory)
        self.assertEqual(len(history), 1)
        self.assertTrue(history.date_to)

    # --- noop write: nothing happens -------------------------------

    def test_writing_same_employee_does_not_create_duplicate_row(self):
        self.region.rsm_employee_id = self.emp_rsm
        self.assertEqual(len(self._all_assignments(self.region)), 1)

        self.region.rsm_employee_id = self.emp_rsm
        self.assertEqual(
            len(self._all_assignments(self.region)), 1,
            "Re-assigning the same employee must not create a new row.",
        )

    def test_writing_unrelated_field_does_not_touch_history(self):
        self.region.rsm_employee_id = self.emp_rsm
        before = self._all_assignments(self.region).ids

        self.region.write({"name": "Region Renamed %s" % self.suffix})

        after = self._all_assignments(self.region).ids
        self.assertEqual(before, after)

    # --- coverage across every zone level -------------------------

    def test_history_is_synced_for_every_zone_level(self):
        cases = [
            (self.country, "gm_employee_id", "gm", self.emp_gm),
            (self.cluster, "agm_employee_id", "agm", self.emp_agm),
            (self.division, "dsm_employee_id", "dsm", self.emp_dsm),
            (self.region, "rsm_employee_id", "rsm", self.emp_rsm),
            (self.area, "asm_employee_id", "asm", self.emp_asm),
            (self.territory, "so_employee_id", "so", self.emp_so),
        ]
        for zone, field_name, role, employee in cases:
            zone.write({field_name: employee.id})
            opens = self._open_assignments(zone)
            self.assertEqual(
                len(opens), 1,
                "Expected exactly one open assignment after assigning "
                "%s on %s, got %s" % (role, zone._name, len(opens)),
            )
            self.assertEqual(opens.designation, role)
            self.assertEqual(opens.employee_id, employee)
            self.assertEqual(opens.zone_model, zone._name)
            self.assertEqual(opens.zone_res_id, zone.id)
