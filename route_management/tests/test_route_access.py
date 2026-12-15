# -*- coding: utf-8 -*-
from datetime import date

from odoo.exceptions import AccessError

from .common import RouteManagementCommon


class TestRouteAccessRights(RouteManagementCommon):
    """Three-tier access: User (schedules read-only), Manager (zone-scoped), Admin (all)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.route = cls._make_route(name="Access Route %s" % cls.suffix)
        cls.route_other = cls._make_route(
            name="Other Route %s" % cls.suffix,
            territory=cls.territory_other,
        )
        cls.schedule_so = cls.Schedule.create({
            "employee_id": cls.emp_so.id,
            "date_start": cls.date_start,
            "date_end": cls.date_end,
        })
        cls.schedule_other = cls.Schedule.create({
            "employee_id": cls.emp_so_other.id,
            "date_start": cls.date_start,
            "date_end": cls.date_end,
        })

    def test_so_user_cannot_read_routes(self):
        Route = self.Route.with_user(self.user_so)
        with self.assertRaises(AccessError):
            Route.search([])

    def test_so_user_can_read_own_schedule(self):
        Schedule = self.Schedule.with_user(self.user_so)
        schedules = Schedule.search([("id", "=", self.schedule_so.id)])
        self.assertEqual(schedules, self.schedule_so)

    def test_so_user_cannot_read_other_schedule(self):
        Schedule = self.Schedule.with_user(self.user_so)
        with self.assertRaises(AccessError):
            Schedule.browse(self.schedule_other.id).read(["name"])

    def test_so_user_cannot_create_schedule(self):
        Schedule = self.Schedule.with_user(self.user_so)
        with self.assertRaises(AccessError):
            Schedule.create({
                "employee_id": self.emp_so.id,
                "date_start": date(2026, 9, 1),
                "date_end": date(2026, 9, 5),
            })

    def test_asm_manager_can_read_route_in_zone(self):
        Route = self.Route.with_user(self.user_asm)
        route = Route.browse(self.route.id)
        self.assertTrue(route.name)

    def test_asm_manager_cannot_read_route_outside_zone(self):
        Route = self.Route.with_user(self.user_asm)
        with self.assertRaises(AccessError):
            Route.browse(self.route_other.id).read(["name"])

    def test_asm_manager_can_create_schedule_in_zone(self):
        Schedule = self.Schedule.with_user(self.user_asm)
        schedule = Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": date(2026, 9, 1),
            "date_end": date(2026, 9, 5),
        })
        self.assertTrue(schedule.id)

    def test_admin_sees_all_routes(self):
        Route = self.Route.with_user(self.env.ref("base.user_admin"))
        routes = Route.search([
            ("id", "in", [self.route.id, self.route_other.id]),
        ])
        self.assertEqual(len(routes), 2)

    def test_asm_manager_sees_so_in_zone_on_roster(self):
        Employee = self.Employee.with_user(self.user_asm).with_context(
            route_assignment_roster=True
        )
        employees = Employee.search([("id", "=", self.emp_so.id)])
        self.assertEqual(employees, self.emp_so)

    def test_asm_manager_sees_all_employees_outside_roster(self):
        Employee = self.Employee.with_user(self.user_asm)
        self.assertGreater(Employee.search_count([]), 1)

    def test_asm_manager_cannot_read_so_outside_zone_on_roster(self):
        Employee = self.Employee.with_user(self.user_asm).with_context(
            route_assignment_roster=True
        )
        with self.assertRaises(AccessError):
            Employee.browse(self.emp_so_other.id).read(["name"])

    def test_asm_manager_can_assign_route_in_zone_on_roster(self):
        route = self._make_route(name="Roster Route %s" % self.suffix)
        Employee = self.Employee.with_user(self.user_asm).with_context(
            route_assignment_roster=True
        )
        Employee.browse(self.emp_so.id).write({"route_ids": [(4, route.id)]})
        self.assertIn(route, self.emp_so.route_ids)

    def test_asm_manager_cannot_assign_route_outside_zone_on_roster(self):
        Employee = self.Employee.with_user(self.user_asm).with_context(
            route_assignment_roster=True
        )
        with self.assertRaises(AccessError):
            Employee.browse(self.emp_so_other.id).write(
                {"route_ids": [(4, self.route_other.id)]}
            )

    def test_route_admin_sees_all_sos_on_roster(self):
        user = self.user_asm
        user.write({"groups_id": [(4, self.group_admin.id)]})
        Employee = self.Employee.with_user(user).with_context(
            route_assignment_roster=True
        )
        employees = Employee.search([
            ("id", "in", [self.emp_so.id, self.emp_so_other.id]),
        ])
        self.assertEqual(len(employees), 2)

    def test_route_assignment_writes_history_log(self):
        route = self._make_route(name="History Route %s" % self.suffix)
        self.emp_so.write({"route_ids": [(4, route.id)]})
        logs = self.env["route.officer.assignment.log"].search([
            ("employee_id", "=", self.emp_so.id),
            ("route_id", "=", route.id),
            ("action", "=", "assign"),
        ])
        self.assertTrue(logs)
        self.emp_so.write({"route_ids": [(3, route.id)]})
        unassign = self.env["route.officer.assignment.log"].search([
            ("employee_id", "=", self.emp_so.id),
            ("route_id", "=", route.id),
            ("action", "=", "unassign"),
        ])
        self.assertTrue(unassign)
