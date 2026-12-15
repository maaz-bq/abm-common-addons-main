# -*- coding: utf-8 -*-
from .common import RouteManagementCommon


class TestRouteAdhocRouteAdd(RouteManagementCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Visit = cls.env["route.schedule.visit"]

    def _running_line(self):
        route = self._route_with_customers([self.partner_near])
        schedule = self._running_schedule(
            self.emp_so, self.date_start, self.date_start,
        )
        line = schedule.line_ids.filtered(
            lambda l: l.schedule_date == self.date_start
        )[:1]
        self.assertTrue(line)
        return line, route

    def _route_with_customers(self, partners):
        route = self._make_route(employees=[self.emp_so])
        for index, partner in enumerate(partners):
            self.RoutePoint.create({
                "route_id": route.id,
                "partner_id": partner.id,
                "sequence": (index + 1) * 10,
            })
        return route

    def _make_mobile_draft_customer(self, label="MobileNew"):
        vals = {
            "name": "%s %s" % (label, self.suffix),
            "mobile": "017%s" % self.suffix[:8],
        }
        if "customer_rank" in self.Partner._fields:
            vals["customer_rank"] = 1
        if "is_from_mobile" in self.Partner._fields:
            vals["is_from_mobile"] = True
        if "state" in self.Partner._fields:
            vals["state"] = "draft"
        return self.Partner.create(vals)

    def test_adhoc_existing_customer_flags(self):
        line, route = self._running_line()
        visit = self.Visit.create_adhoc_visit(line, self.partner_mid)
        self.assertTrue(visit.is_adhoc_visit)
        self.assertFalse(visit.is_new_customer_visit)
        self.assertTrue(visit.is_out_of_route_visit)

    def test_adhoc_new_customer_queues_partner_on_complete(self):
        line, route = self._running_line()
        partner = self._make_mobile_draft_customer()
        visit = self.Visit.create_adhoc_visit(line, partner)
        self.assertTrue(visit.is_new_customer_visit)
        visit.write({
            "state": "completed",
            "end_latitude": 23.82,
            "end_longitude": 90.42,
        })
        self.assertEqual(partner.route_add_state, "pending")
        self.assertEqual(partner.route_add_proposed_route_id, route)
        self.assertEqual(partner.route_add_source_visit_id, visit)

    def test_terminal_route_add_state_not_requeued_on_complete(self):
        line, route = self._running_line()
        partner = self._make_mobile_draft_customer("Second")
        visit = self.Visit.create_adhoc_visit(line, partner)
        visit.write({"state": "completed"})
        partner.with_user(self.user_asm).action_route_add_skip()
        self.assertEqual(partner.route_add_state, "skipped")
        visit.write({"notes": "re-complete should not requeue"})
        self.assertEqual(partner.route_add_state, "skipped")

    def test_manager_add_creates_route_point(self):
        line, route = self._running_line()
        partner = self._make_mobile_draft_customer("AddMe")
        visit = self.Visit.create_adhoc_visit(line, partner)
        visit.write({
            "state": "completed",
            "end_latitude": 23.825,
            "end_longitude": 90.425,
        })
        partner.with_user(self.user_asm).action_route_add_confirm()
        self.assertEqual(partner.route_add_state, "added")
        self.assertEqual(partner.route_id, route)
        self.assertAlmostEqual(partner.customer_latitude, 23.825)
        self.assertEqual(visit.route_point_id.route_id, route)

    def test_manager_skip_when_on_other_route(self):
        route_a = self._make_route(name="Route A %s" % self.suffix, employees=[self.emp_so])
        route_b = self._make_route(name="Route B %s" % self.suffix, employees=[self.emp_so])
        self.RoutePoint.create({
            "route_id": route_b.id,
            "partner_id": self.partner_near.id,
            "sequence": 10,
        })
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_start,
        })
        self._generate_schedule_lines(schedule, routes=[route_b])
        schedule.action_start()
        line = schedule.line_ids.filtered(
            lambda l: l.schedule_date == self.date_start
        )[:1]
        self.assertEqual(line.route_id, route_b)
        partner = self._make_mobile_draft_customer("Conflict")
        visit = self.Visit.create_adhoc_visit(line, partner)
        visit.write({"state": "completed"})
        self.assertEqual(partner.route_add_proposed_route_id, route_b)
        self.RoutePoint.create({
            "route_id": route_a.id,
            "partner_id": partner.id,
            "sequence": 10,
        })
        partner.with_user(self.user_asm).action_route_add_confirm()
        self.assertEqual(partner.route_add_state, "skipped")
        self.assertEqual(partner.route_id, route_a)
        self.assertFalse(partner.route_point_ids.filtered(lambda p: p.route_id == route_b))
