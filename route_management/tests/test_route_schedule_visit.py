# -*- coding: utf-8 -*-
from datetime import date

from odoo.exceptions import UserError

from .common import RouteManagementCommon


class TestRouteScheduleVisit(RouteManagementCommon):
    """Per-customer visits synced from route points and execution lifecycle."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Visit = cls.env["route.schedule.visit"]

    def _route_with_customers(self, partners=None):
        partners = partners or [
            self.partner_near,
            self.partner_mid,
            self.partner_far,
        ]
        route = self._make_route(employees=[self.emp_so])
        for index, partner in enumerate(partners):
            self.RoutePoint.create({
                "route_id": route.id,
                "partner_id": partner.id,
                "sequence": (index + 1) * 10,
            })
        return route

    def test_visit_amounts_default_zero(self):
        self._route_with_customers()
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_start,
        })
        self._generate_schedule_lines(schedule)
        visit = schedule.visit_ids[:1]
        self.assertEqual(visit.sale_order_amount, 0.0)
        self.assertEqual(visit.customer_payment_amount, 0.0)
        visit.write({
            "sale_order_amount": 1500.0,
            "customer_payment_amount": 500.0,
        })
        self.assertEqual(visit.sale_order_amount, 1500.0)
        self.assertEqual(visit.customer_payment_amount, 500.0)

    def test_visits_created_when_lines_generated(self):
        route = self._route_with_customers()
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_start,
        })
        self._generate_schedule_lines(schedule)
        self.assertEqual(len(schedule.line_ids), 1)
        line = schedule.line_ids
        self.assertEqual(line.visit_count, 3)
        self.assertTrue(all(v.state == "draft" for v in line.visit_ids))
        partners = set(line.visit_ids.mapped("partner_id"))
        self.assertEqual(partners, set(route.point_ids.mapped("partner_id")))

    def test_start_moves_draft_visits_to_planned(self):
        self._route_with_customers()
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self._generate_schedule_lines(schedule)
        schedule.action_start()
        self.assertEqual(schedule.state, "running")
        self.assertTrue(all(v.state == "planned" for v in schedule.visit_ids))

    def test_reset_planned_to_draft_leaves_completed(self):
        route = self._route_with_customers()
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_start,
        })
        self._generate_schedule_lines(schedule)
        schedule.action_start()
        visit = schedule.visit_ids[0]
        visit.write({"state": "completed"})
        schedule.action_reset_to_draft()
        self.assertEqual(schedule.state, "draft")
        visit = self.Visit.browse(visit.id)
        self.assertEqual(visit.state, "completed")
        others = schedule.visit_ids - visit
        self.assertTrue(all(v.state == "draft" for v in others))

    def test_reset_blocked_when_visit_in_progress(self):
        self._route_with_customers()
        schedule = self._running_schedule(
            self.emp_so, self.date_start, self.date_start,
        )
        schedule.visit_ids[0].write({"state": "in_progress"})
        with self.assertRaises(UserError):
            schedule.action_reset_to_draft()

    def test_running_schedule_allows_visit_execution(self):
        self._route_with_customers()
        schedule = self._running_schedule(
            self.emp_so, self.date_start, self.date_start,
        )
        visit = schedule.visit_ids[0]
        visit.write({
            "state": "in_progress",
            "start_time": 9.5,
            "start_latitude": 23.81,
            "start_longitude": 90.41,
        })
        self.assertEqual(visit.state, "in_progress")

    def test_running_schedule_blocks_line_structure(self):
        self._route_with_customers()
        schedule = self._running_schedule(
            self.emp_so, self.date_start, self.date_start,
        )
        line = schedule.line_ids[0]
        with self.assertRaises(UserError):
            line.write({"route_id": False})
        with self.assertRaises(UserError):
            line.write({"schedule_date": date(2026, 8, 15)})

    def test_route_change_resyncs_draft_visits(self):
        route_a = self._route_with_customers([self.partner_near])
        route_b = self._make_route(
            name="Route B %s" % self.suffix,
            employees=[self.emp_so],
        )
        self.RoutePoint.create({
            "route_id": route_b.id,
            "partner_id": self.partner_mid.id,
            "sequence": 10,
        })
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_start,
        })
        self._generate_schedule_lines(schedule)
        line = schedule.line_ids
        self.assertEqual(
            set(line.visit_ids.mapped("partner_id").ids),
            {self.partner_near.id},
        )
        line.write({"route_id": route_b.id})
        self.assertEqual(
            set(line.visit_ids.mapped("partner_id").ids),
            {self.partner_mid.id},
        )

    def test_so_user_can_write_own_visit(self):
        self._route_with_customers()
        schedule = self._running_schedule(
            self.emp_so, self.date_start, self.date_start,
        )
        visit = schedule.visit_ids[0].with_user(self.user_so)
        visit.write({"state": "in_progress", "notes": "On site"})
