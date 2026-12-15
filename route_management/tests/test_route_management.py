# -*- coding: utf-8 -*-
# -*- coding: utf-8 -*-
from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError

from .common import RouteManagementCommon


class TestRouteCreateAndZones(RouteManagementCommon):
    """Route create, zone fill, and allowed-zone logic."""

    def test_create_fills_zone_ancestors_from_territory(self):
        route = self._make_route()
        self.assertEqual(route.sale_area_id, self.area)
        self.assertEqual(route.sale_region_id, self.region)
        self.assertEqual(route.sale_division_id, self.division)
        self.assertEqual(route.sale_cluster_id, self.cluster)
        self.assertEqual(route.country_id, self.country)

    def test_admin_can_create_route(self):
        route = self._make_route(name="Admin Route %s" % self.suffix)
        self.assertTrue(route.id)
        self.assertEqual(route.point_count, 0)

    def test_so_user_cannot_create_route(self):
        Route = self.Route.with_user(self.user_so)
        with self.assertRaises((AccessError, UserError)):
            Route.create({
                "name": "SO Forbidden %s" % self.suffix,
                "sale_territory_id": self.territory.id,
            })

    def test_asm_user_can_create_route_in_assigned_area(self):
        Route = self.Route.with_user(self.user_asm)
        route = Route.create({
            "name": "ASM Route %s" % self.suffix,
            "sale_territory_id": self.territory.id,
            "start_latitude": self.start_lat,
            "start_longitude": self.start_lon,
        })
        self.assertTrue(route.id)
        self.assertEqual(route.sale_area_id, self.area)

    def test_agm_manager_can_create_route_without_territory(self):
        Route = self.Route.with_user(self.user_agm)
        route = Route.create({"name": "AGM New %s" % self.suffix})
        self.assertTrue(route.id)
        route = Route.browse(route.id)
        self.assertFalse(route.sale_territory_id)
        route.write({"sale_territory_id": self.territory.id})
        self.assertEqual(route.sale_cluster_id, self.cluster)

    def test_agm_territory_picker_domain_excludes_other_cluster(self):
        Route = self.Route.with_user(self.user_agm)
        domain = Route.get_territory_picker_domain()
        allowed_ids = domain[0][2]
        self.assertIn(self.territory.id, allowed_ids)
        self.assertIn(self.territory_other.id, allowed_ids)
        self.assertNotIn(self.territory_cluster_other.id, allowed_ids)

    def test_route_admin_with_zone_assignment_stays_zone_scoped(self):
        user = self.user_agm
        user.write({"groups_id": [(4, self.group_admin.id)]})
        Route = self.Route.with_user(user)
        self.assertFalse(Route._user_is_unrestricted())
        domain = Route.get_territory_picker_domain()
        allowed_ids = domain[0][2]
        self.assertNotIn(self.territory_cluster_other.id, allowed_ids)

    def test_settings_user_with_zone_assignment_stays_zone_scoped(self):
        user = self.user_agm
        user.write({"groups_id": [(4, self.env.ref("base.group_system").id)]})
        self.territory_cluster_other.write({"so_employee_id": self.emp_agm.id})
        Route = self.Route.with_user(user)
        self.assertFalse(Route._user_is_unrestricted())
        domain = Route.get_territory_picker_domain()
        allowed_ids = domain[0][2]
        self.assertNotIn(self.territory_cluster_other.id, allowed_ids)

    def test_other_manager_cannot_read_draft_route_without_territory(self):
        route = self.Route.with_user(self.user_agm).create({
            "name": "AGM Draft %s" % self.suffix,
        })
        Route = self.Route.with_user(self.user_asm)
        with self.assertRaises(AccessError):
            Route.browse(route.id).read(["name"])

    def test_asm_user_cannot_create_route_outside_assigned_area(self):
        Route = self.Route.with_user(self.user_asm)
        with self.assertRaises(ValidationError):
            Route.create({
                "name": "ASM Outside %s" % self.suffix,
                "sale_territory_id": self.territory_other.id,
            })

    def test_asm_allowed_zones_include_descendants_not_siblings(self):
        allowed = self.Route.with_user(self.user_asm)._get_allowed_zones()
        self.assertFalse(allowed["unrestricted"])
        self.assertTrue(allowed["can_create"])
        self.assertIn(self.area, allowed["area"])
        self.assertNotIn(self.area_other, allowed["area"])
        self.assertIn(self.territory, allowed["territory"])
        self.assertNotIn(self.territory_other, allowed["territory"])
        # Parent chain is present so the cascade can be filled.
        self.assertIn(self.region, allowed["region"])
        self.assertIn(self.cluster, allowed["cluster"])
        self.assertIn(self.country, allowed["country"])

    def test_fields_view_get_territory_domain_unrestricted(self):
        arch = self.Route.fields_view_get(view_type="form")["arch"]
        from lxml import etree
        node = etree.XML(arch).xpath("//field[@name='sale_territory_id']")[0]
        self.assertEqual(node.get("domain"), "[]")

    def test_fields_view_get_territory_domain_asm_restricted(self):
        Route = self.Route.with_user(self.user_asm)
        arch = Route.fields_view_get(view_type="form")["arch"]
        from lxml import etree
        node = etree.XML(arch).xpath("//field[@name='sale_territory_id']")[0]
        domain = node.get("domain") or ""
        self.assertIn("'id'", domain)
        self.assertIn("'in'", domain)
        self.assertIn(str(self.territory.id), domain)
        self.assertNotIn(str(self.territory_other.id), domain)

    def test_related_zone_ancestors_follow_territory(self):
        route = self._make_route()
        self.assertEqual(route.sale_area_id, self.area)
        self.assertEqual(route.sale_region_id, self.region)
        self.assertEqual(route.sale_division_id, self.division)
        self.assertEqual(route.sale_cluster_id, self.cluster)
        self.assertEqual(route.country_id, self.country)
        route.write({"sale_territory_id": self.territory_other.id})
        self.assertEqual(route.sale_area_id, self.area_other)
        self.assertEqual(route.sale_territory_id, self.territory_other)


class TestRouteSelectTerritory(RouteManagementCommon):
    """Select Sales Territory button / zone assignment."""

    def test_open_select_territory_ok_in_draft(self):
        route = self._make_route()
        action = route.action_open_select_territory()
        self.assertEqual(action["type"], "ir.actions.act_window")
        self.assertEqual(action["res_model"], "sale.territory")
        self.assertEqual(action["target"], "new")
        self.assertEqual(action["context"]["route_id_for_selection"], route.id)

    def test_pick_territory_from_list(self):
        route = self._make_route()
        self.territory_other.with_context(
            route_id_for_selection=route.id
        ).action_pick_for_route()
        self.assertEqual(route.sale_territory_id, self.territory_other)

    def test_assign_territory_updates_related_zones(self):
        route = self._make_route()
        route.write({"sale_territory_id": self.territory_other.id})
        self.assertEqual(route.sale_territory_id, self.territory_other)
        self.assertEqual(route.sale_area_id, self.area_other)

    def test_select_territory_blocked_when_validated(self):
        route = self._make_route()
        route.action_validate()
        with self.assertRaises(UserError):
            route.action_open_select_territory()

    def test_asm_territory_picker_domain_excludes_other_areas(self):
        Route = self.Route.with_user(self.user_asm)
        domain = Route.get_territory_picker_domain()
        self.assertEqual(domain[0][0], "id")
        self.assertEqual(domain[0][1], "in")
        allowed_ids = domain[0][2]
        self.assertIn(self.territory.id, allowed_ids)
        self.assertNotIn(self.territory_other.id, allowed_ids)

    def test_asm_open_select_territory_limits_domain(self):
        route = self._make_route()
        Route = self.Route.with_user(self.user_asm)
        action = Route.browse(route.id).action_open_select_territory()
        allowed_ids = action["domain"][0][2]
        self.assertIn(self.territory.id, allowed_ids)
        self.assertNotIn(self.territory_other.id, allowed_ids)

    def test_asm_cannot_pick_territory_outside_zone(self):
        route = self._make_route()
        Territory = self.env["sale.territory"].with_user(self.user_asm)
        with self.assertRaises(ValidationError):
            Territory.browse(self.territory_other.id).with_context(
                route_id_for_selection=route.id,
            ).action_pick_for_route()

    def test_asm_territory_search_limited_to_assigned_area(self):
        Territory = self.env["sale.territory"].with_user(self.user_asm)
        visible = Territory.search([])
        self.assertIn(self.territory, visible)
        self.assertNotIn(self.territory_other, visible)

    def test_asm_sales_officer_picker_domain_excludes_other_areas(self):
        Schedule = self.Schedule.with_user(self.user_asm)
        domain = Schedule.get_sales_officer_picker_domain()
        self.assertEqual(domain[0], ("current_designation", "=", "so"))
        territory_clause = domain[1]
        self.assertEqual(territory_clause[0], "sale_territory_ids")
        self.assertEqual(territory_clause[1], "in")
        allowed_territory_ids = territory_clause[2]
        self.assertIn(self.territory.id, allowed_territory_ids)
        self.assertNotIn(self.territory_other.id, allowed_territory_ids)

    def test_asm_cannot_create_schedule_for_so_outside_zone(self):
        Schedule = self.Schedule.with_user(self.user_asm)
        with self.assertRaises(ValidationError):
            Schedule.create({
                "employee_id": self.emp_so_other.id,
                "date_start": self.date_start,
                "date_end": self.date_end,
            })

    def test_asm_can_create_schedule_for_so_in_zone(self):
        Schedule = self.Schedule.with_user(self.user_asm)
        schedule = Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self.assertTrue(schedule.id)

class TestRouteState(RouteManagementCommon):
    """Draft / validated lock on zone fields; points and start coords stay open."""

    def test_route_starts_in_draft_and_can_validate(self):
        route = self._make_route()
        self.assertEqual(route.state, "draft")
        route.action_validate()
        self.assertEqual(route.state, "validated")
        route.action_reset_to_draft()
        self.assertEqual(route.state, "draft")

    def test_validated_blocks_zone_and_name_writes(self):
        route = self._make_route()
        route.action_validate()
        with self.assertRaises(UserError):
            route.write({"name": "Renamed %s" % self.suffix})
        with self.assertRaises(UserError):
            route.write({"sale_territory_id": self.territory_other.id})

    def test_validated_allows_start_coords_and_points(self):
        route = self._make_route()
        route.action_validate()
        route.write({
            "start_latitude": 23.8,
            "start_longitude": 90.4,
        })
        self.assertAlmostEqual(route.start_latitude, 23.8)
        point = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
        })
        self.assertEqual(point.route_id, route)
        point.unlink()
        self.assertFalse(route.point_ids)

    def test_validated_allows_sort_and_add_customers(self):
        route = self._make_route()
        far = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_far.id,
            "sequence": 10,
        })
        near = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
            "sequence": 20,
        })
        route.action_validate()
        route.action_sort_points_by_distance()
        self.assertLess(near.sequence, far.sequence)
        action = route.action_open_add_customers()
        self.assertEqual(action["res_model"], "route.add.customers.wizard")

    def test_draft_blocks_employee_assignment(self):
        route = self._make_route()
        with self.assertRaises(ValidationError):
            route.write({"employee_ids": [(6, 0, [self.emp_so.id])]})
        with self.assertRaises(ValidationError):
            self.emp_so.write({"route_ids": [(4, route.id)]})

    def test_validated_allows_employee_assignment_change(self):
        route = self._make_route()
        route.action_validate()
        self.emp_so.write({"route_ids": [(4, route.id)]})
        self.assertIn(self.emp_so, route.employee_ids)
        self.emp_so.write({"route_ids": [(3, route.id)]})
        self.assertNotIn(self.emp_so, route.employee_ids)

    def test_reset_to_draft_clears_sales_officers(self):
        route = self._make_route(employees=[self.emp_so])
        self.assertEqual(route.state, "validated")
        self.assertIn(self.emp_so, route.employee_ids)
        route.action_reset_to_draft()
        self.assertEqual(route.state, "draft")
        self.assertFalse(route.employee_ids)


class TestRouteHaversineAndPoints(RouteManagementCommon):
    """Distance math, point uniqueness, and sort-by-distance."""

    def test_haversine_returns_false_for_missing_coords(self):
        self.assertFalse(
            self.Route.haversine_km(self.start_lat, self.start_lon, 0.0, 0.0)
        )
        self.assertFalse(
            self.Route.haversine_km(False, False, 23.8, 90.4)
        )

    def test_haversine_near_partners_ordered_by_distance(self):
        d_near = self.Route.haversine_km(
            self.start_lat, self.start_lon,
            self.partner_near.customer_latitude,
            self.partner_near.customer_longitude,
        )
        d_mid = self.Route.haversine_km(
            self.start_lat, self.start_lon,
            self.partner_mid.customer_latitude,
            self.partner_mid.customer_longitude,
        )
        d_far = self.Route.haversine_km(
            self.start_lat, self.start_lon,
            self.partner_far.customer_latitude,
            self.partner_far.customer_longitude,
        )
        self.assertTrue(d_near < d_mid < d_far)

    def test_point_stores_related_dealer_code_and_coords(self):
        route = self._make_route()
        point = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
            "sequence": 10,
        })
        self.assertEqual(point.partner_code, self.partner_near.partner_code)
        self.assertAlmostEqual(
            point.customer_latitude, self.partner_near.customer_latitude, places=5,
        )
        self.assertTrue(point.distance_km)

    def test_duplicate_partner_on_same_route_raises(self):
        route = self._make_route()
        self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
        })
        with self.assertRaises(Exception):
            self.RoutePoint.create({
                "route_id": route.id,
                "partner_id": self.partner_near.id,
            })

    def test_customer_cannot_be_on_two_routes(self):
        route_a = self._make_route(name="Route A %s" % self.suffix)
        route_b = self._make_route(name="Route B %s" % self.suffix)
        self.RoutePoint.create({
            "route_id": route_a.id,
            "partner_id": self.partner_near.id,
        })
        with self.assertRaises(ValidationError):
            self.RoutePoint.create({
                "route_id": route_b.id,
                "partner_id": self.partner_near.id,
            })

    def test_customer_can_move_route_after_point_removed(self):
        route_a = self._make_route(name="Route A %s" % self.suffix)
        route_b = self._make_route(name="Route B %s" % self.suffix)
        point = self.RoutePoint.create({
            "route_id": route_a.id,
            "partner_id": self.partner_near.id,
        })
        point.unlink()
        self.RoutePoint.create({
            "route_id": route_b.id,
            "partner_id": self.partner_near.id,
        })
        self.assertEqual(route_b.point_ids.partner_id, self.partner_near)

    def test_partner_route_id_follows_route_point(self):
        route = self._make_route()
        self.assertFalse(self.partner_near.route_id)
        point = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
        })
        self.assertEqual(self.partner_near.route_id, route)
        point.unlink()
        self.assertFalse(self.partner_near.route_id)

    def test_cannot_change_partner_on_existing_point(self):
        route = self._make_route()
        point = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
        })
        with self.assertRaises(UserError):
            point.write({"partner_id": self.partner_far.id})
        point.write({"sequence": 50})
        self.assertEqual(point.sequence, 50)
        self.assertEqual(point.partner_id, self.partner_near)

    def test_action_sort_points_by_distance(self):
        route = self._make_route()
        far = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_far.id,
            "sequence": 10,
        })
        near = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
            "sequence": 20,
        })
        mid = self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_mid.id,
            "sequence": 30,
        })
        route.action_sort_points_by_distance()
        ordered = route.point_ids.sorted("sequence")
        self.assertEqual(ordered[0], near)
        self.assertEqual(ordered[1], mid)
        self.assertEqual(ordered[2], far)

    def test_action_open_add_customers_returns_wizard_action(self):
        route = self._make_route()
        action = route.action_open_add_customers()
        self.assertEqual(action["res_model"], "route.add.customers.wizard")
        self.assertEqual(action["context"]["default_route_id"], route.id)
        self.assertEqual(action["context"]["default_partner_ids"], [(6, 0, [])])


class TestRouteAddCustomersWizard(RouteManagementCommon):
    """Add-customers wizard: append, sort, skip duplicates."""

    def test_wizard_defaults_existing_route_customers(self):
        route = self._make_route()
        self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_near.id,
        })
        self.RoutePoint.create({
            "route_id": route.id,
            "partner_id": self.partner_mid.id,
        })
        defaults = self.AddWizard.with_context(
            default_route_id=route.id
        ).default_get(["route_id", "partner_ids"])
        self.assertEqual(defaults.get("route_id"), route.id)
        self.assertEqual(
            set(defaults["partner_ids"][0][2]),
            {self.partner_near.id, self.partner_mid.id},
        )

    def test_wizard_requires_at_least_one_customer(self):
        route = self._make_route()
        wiz = self.AddWizard.create({"route_id": route.id})
        with self.assertRaises(UserError):
            wiz.action_add()

    def test_wizard_adds_partners_sorted_by_distance(self):
        route = self._make_route()
        wiz = self.AddWizard.create({
            "route_id": route.id,
            "partner_ids": [(6, 0, [
                self.partner_far.id,
                self.partner_near.id,
                self.partner_mid.id,
            ])],
        })
        wiz.action_add()
        ordered = route.point_ids.sorted("sequence")
        self.assertEqual(
            ordered.mapped("partner_id"),
            self.partner_near | self.partner_mid | self.partner_far,
        )

    def test_wizard_blocks_customer_already_on_another_route(self):
        route_a = self._make_route(name="Route A %s" % self.suffix)
        route_b = self._make_route(name="Route B %s" % self.suffix)
        self.RoutePoint.create({
            "route_id": route_a.id,
            "partner_id": self.partner_near.id,
        })
        wiz = self.AddWizard.create({
            "route_id": route_b.id,
            "partner_ids": [(6, 0, [self.partner_near.id])],
        })
        with self.assertRaises(ValidationError):
            wiz.action_add()

    def test_wizard_appends_without_removing_existing(self):
        route = self._make_route()
        self.AddWizard.create({
            "route_id": route.id,
            "partner_ids": [(6, 0, [self.partner_near.id])],
        }).action_add()
        self.assertEqual(len(route.point_ids), 1)

        self.AddWizard.create({
            "route_id": route.id,
            "partner_ids": [(6, 0, [
                self.partner_near.id,
                self.partner_mid.id,
            ])],
        }).action_add()
        self.assertEqual(len(route.point_ids), 2)
        self.assertIn(self.partner_near, route.point_ids.mapped("partner_id"))
        self.assertIn(self.partner_mid, route.point_ids.mapped("partner_id"))

    def test_wizard_places_no_geo_partners_after_geocoded(self):
        route = self._make_route()
        self.AddWizard.create({
            "route_id": route.id,
            "partner_ids": [(6, 0, [
                self.partner_no_geo.id,
                self.partner_far.id,
            ])],
        }).action_add()
        ordered = route.point_ids.sorted("sequence")
        self.assertEqual(ordered[0].partner_id, self.partner_far)
        self.assertEqual(ordered[1].partner_id, self.partner_no_geo)


class TestRouteEmployeeAssignment(RouteManagementCommon):
    """M2M assignment between routes and sales officers."""

    def test_so_assigned_to_territory_gets_validated_routes(self):
        self.territory.write({"so_employee_id": False})
        route_a = self._make_route(name="Route A %s" % self.suffix)
        route_b = self._make_route(name="Route B %s" % self.suffix)
        draft = self.Route.create({
            "name": "Draft %s" % self.suffix,
            "sale_territory_id": self.territory.id,
        })
        self.territory.write({"so_employee_id": self.emp_so.id})
        self.assertIn(route_a, self.emp_so.route_ids)
        self.assertIn(route_b, self.emp_so.route_ids)
        self.assertNotIn(draft, self.emp_so.route_ids)

    def test_so_removed_from_territory_loses_its_routes(self):
        route = self._make_route(employees=[self.emp_so])
        self.territory.write({"so_employee_id": False})
        self.assertNotIn(route, self.emp_so.route_ids)
        self.assertFalse(route.employee_ids)

    def test_so_change_transfers_territory_routes(self):
        route = self._make_route(employees=[self.emp_so])
        self.territory.write({"so_employee_id": self.emp_so_other.id})
        self.assertNotIn(route, self.emp_so.route_ids)
        self.assertIn(route, self.emp_so_other.route_ids)

    def test_so_keeps_routes_from_other_territories_when_removed(self):
        route_own = self._make_route(employees=[self.emp_so])
        route_other = self._make_route(
            name="Other SO Route %s" % self.suffix,
            territory=self.territory_other,
        )
        self.territory_other.write({"so_employee_id": self.emp_so.id})
        self.territory.write({"so_employee_id": False})
        self.assertNotIn(route_own, self.emp_so.route_ids)
        self.assertIn(route_other, self.emp_so.route_ids)

    def test_route_validation_auto_assigns_territory_so(self):
        self.territory.write({"so_employee_id": self.emp_so.id})
        route = self._make_route(employees=None)
        route.action_validate()
        self.assertIn(self.emp_so, route.employee_ids)
        self.assertIn(route, self.emp_so.route_ids)

    def test_second_territory_assignment_clears_stale_draft_routes(self):
        self.territory.write({"so_employee_id": False})
        route_valid = self._make_route(name="Valid %s" % self.suffix)
        draft = self.Route.create({
            "name": "Draft %s" % self.suffix,
            "sale_territory_id": self.territory_other.id,
        })
        # Simulate legacy data: draft route linked in the M2M table.
        self.env.cr.execute(
            """
            INSERT INTO route_route_hr_employee_rel (route_id, employee_id)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            """,
            (draft.id, self.emp_so.id),
        )
        self.emp_so.invalidate_cache(["route_ids"])
        draft.invalidate_cache(["employee_ids"])

        self.territory.write({"so_employee_id": self.emp_so.id})
        self.assertIn(route_valid, self.emp_so.route_ids)

        self.territory_other.write({"so_employee_id": self.emp_so.id})
        self.assertIn(route_valid, self.emp_so.route_ids)
        self.assertNotIn(draft, self.emp_so.route_ids)
        self.assertFalse(draft.employee_ids)

    def test_assign_so_on_matching_territory(self):
        route = self._make_route(employees=[self.emp_so])
        self.assertIn(route, self.emp_so.route_ids)
        self.assertIn(self.emp_so, route.employee_ids)

    def test_assign_so_from_employee_side(self):
        route = self._make_route()
        route.action_validate()
        self.emp_so.route_ids = [(4, route.id)]
        self.assertIn(self.emp_so, route.employee_ids)

    def test_cannot_assign_so_of_other_territory_to_route(self):
        route = self._make_route(territory=self.territory)
        route.action_validate()
        with self.assertRaises(ValidationError):
            route.write({"employee_ids": [(6, 0, [self.emp_so_other.id])]})

    def test_cannot_assign_route_of_other_territory_on_employee(self):
        route_other = self._make_route(
            name="Other Route %s" % self.suffix,
            territory=self.territory_other,
            employees=[self.emp_so_other],
        )
        with self.assertRaises(ValidationError):
            self.emp_so.write({"route_ids": [(4, route_other.id)]})


class TestRouteSchedule(RouteManagementCommon):
    """Schedule sequence, line generation, and date constraints."""

    def test_schedule_gets_sequence_name(self):
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self.assertTrue(schedule.name)
        self.assertNotEqual(schedule.name, "New")
        self.assertTrue(schedule.name.startswith("RTS/"))
        self.assertFalse(schedule.line_ids)

    def test_create_does_not_auto_generate_lines(self):
        self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self.assertFalse(schedule.line_ids)

    def test_action_generate_lines_opens_wizard(self):
        route = self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        action = schedule.action_generate_lines()
        self.assertEqual(action["res_model"], "route.schedule.generate.wizard")
        self.assertFalse(schedule.line_ids)

    def test_generate_lines_creates_one_per_day(self):
        route = self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self._generate_schedule_lines(schedule)
        self.assertEqual(len(schedule.line_ids), 3)
        self.assertEqual(schedule.line_count, 3)
        self.assertTrue(all(line.employee_id == self.emp_so for line in schedule.line_ids))
        self.assertTrue(all(line.route_id == route for line in schedule.line_ids))
        dates = set(schedule.line_ids.mapped("schedule_date"))
        self.assertEqual(len(dates), 3)

    def test_generate_lines_replaces_existing(self):
        route = self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self._generate_schedule_lines(schedule)
        first_ids = set(schedule.line_ids.ids)
        self.assertEqual(len(first_ids), 3)
        self._generate_schedule_lines(schedule)
        self.assertEqual(len(schedule.line_ids), 3)
        self.assertTrue(all(line.route_id == route for line in schedule.line_ids))
        self.assertFalse(first_ids & set(schedule.line_ids.ids))

    def test_generate_lines_requires_employee(self):
        schedule = self.Schedule.new({
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        with self.assertRaises(UserError):
            schedule.action_generate_lines()

    def test_end_before_start_raises(self):
        with self.assertRaises(ValidationError):
            self.Schedule.create({
                "employee_id": self.emp_so.id,
                "date_start": self.date_end,
                "date_end": self.date_start,
            })

    def test_line_outside_range_raises(self):
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        with self.assertRaises(ValidationError):
            self.ScheduleLine.create({
                "schedule_id": schedule.id,
                "schedule_date": date(2026, 9, 1),
                "employee_id": self.emp_so.id,
            })

    def test_multiple_routes_alternate_across_days(self):
        route1 = self._make_route(name="R1 %s" % self.suffix, employees=[self.emp_so])
        route2 = self._make_route(name="R2 %s" % self.suffix, employees=[self.emp_so])
        route3 = self._make_route(name="R3 %s" % self.suffix, employees=[self.emp_so])
        # 4 days from date_start (Aug 1): R1, R2, R3, R1
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": date(2026, 8, 4),
        })
        self._generate_schedule_lines(schedule)
        lines = schedule.line_ids.sorted("schedule_date")
        self.assertEqual(len(lines), 4)
        self.assertEqual(
            [line.route_id for line in lines],
            [route1, route2, route3, route1],
        )
        self.assertTrue(all(line.employee_id == self.emp_so for line in lines))

    def test_regenerate_after_employee_change(self):
        route_so = self._make_route(name="SO route %s" % self.suffix, employees=[self.emp_so])
        route_other = self._make_route(
            name="Other route %s" % self.suffix,
            territory=self.territory_other,
            employees=[self.emp_so_other],
        )
        schedule = self.Schedule.create({
            "employee_id": self.emp_so_other.id,
            "date_start": self.date_start,
            "date_end": self.date_start,
        })
        self._generate_schedule_lines(schedule)
        self.assertEqual(schedule.line_ids.route_id, route_other)
        schedule.write({"employee_id": self.emp_so.id})
        self._generate_schedule_lines(schedule)
        self.assertEqual(len(schedule.line_ids), 1)
        self.assertEqual(schedule.line_ids.employee_id, self.emp_so)
        self.assertEqual(schedule.line_ids.route_id, route_so)

    def test_schedule_starts_in_draft_and_can_run(self):
        self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self.assertEqual(schedule.state, "draft")
        self._generate_schedule_lines(schedule)
        schedule.action_start()
        self.assertEqual(schedule.state, "running")
        schedule.action_reset_to_draft()
        self.assertEqual(schedule.state, "draft")

    def test_cannot_start_without_lines(self):
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        with self.assertRaises(UserError):
            schedule.action_start()

    def test_cannot_generate_lines_while_running(self):
        self._make_route(employees=[self.emp_so])
        schedule = self._running_schedule(self.emp_so, self.date_start, self.date_end)
        with self.assertRaises(UserError):
            schedule.action_generate_lines()

    def test_running_schedule_blocks_line_edits(self):
        self._make_route(employees=[self.emp_so])
        schedule = self._running_schedule(self.emp_so, self.date_start, self.date_end)
        line = schedule.line_ids[0]
        with self.assertRaises(UserError):
            line.write({"route_id": False})
        with self.assertRaises(UserError):
            line.unlink()
        with self.assertRaises(UserError):
            self.ScheduleLine.create({
                "schedule_id": schedule.id,
                "schedule_date": self.date_start,
                "employee_id": self.emp_so.id,
            })

    def test_running_schedule_blocks_header_edits_and_unlink(self):
        self._make_route(employees=[self.emp_so])
        schedule = self._running_schedule(self.emp_so, self.date_start, self.date_end)
        with self.assertRaises(UserError):
            schedule.write({"date_end": date(2026, 8, 20)})
        with self.assertRaises(UserError):
            schedule.write({"employee_id": self.emp_so_other.id})
        with self.assertRaises(UserError):
            schedule.unlink()

    def test_reset_to_draft_makes_lines_editable_again(self):
        self._make_route(employees=[self.emp_so])
        schedule = self._running_schedule(self.emp_so, self.date_start, self.date_end)
        schedule.action_reset_to_draft()
        schedule.line_ids[0].write({"route_id": False})
        self.assertFalse(schedule.line_ids[0].route_id)
        schedule.write({"date_end": date(2026, 8, 20)})
        self.assertEqual(schedule.date_end, date(2026, 8, 20))

    def test_overlapping_running_schedules_same_officer_raise(self):
        self._make_route(employees=[self.emp_so])
        self._running_schedule(self.emp_so, date(2026, 8, 1), date(2026, 8, 10))
        with self.assertRaises(ValidationError):
            self._running_schedule(self.emp_so, date(2026, 8, 10), date(2026, 8, 20))

    def test_non_overlapping_running_schedules_same_officer_allowed(self):
        self._make_route(employees=[self.emp_so])
        first = self._running_schedule(self.emp_so, date(2026, 8, 1), date(2026, 8, 10))
        second = self._running_schedule(self.emp_so, date(2026, 8, 11), date(2026, 8, 20))
        self.assertEqual(first.state, "running")
        self.assertEqual(second.state, "running")

    def test_overlapping_draft_schedules_allowed(self):
        self._make_route(employees=[self.emp_so])
        self._running_schedule(self.emp_so, date(2026, 8, 1), date(2026, 8, 10))
        draft = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": date(2026, 8, 5),
            "date_end": date(2026, 8, 15),
        })
        self.assertEqual(draft.state, "draft")

    def test_overlapping_running_schedules_other_officer_allowed(self):
        self._make_route(employees=[self.emp_so])
        self._make_route(
            name="Other route %s" % self.suffix,
            territory=self.territory_other,
            employees=[self.emp_so_other],
        )
        self._running_schedule(self.emp_so, date(2026, 8, 1), date(2026, 8, 10))
        other = self._running_schedule(
            self.emp_so_other, date(2026, 8, 1), date(2026, 8, 10)
        )
        self.assertEqual(other.state, "running")

    def test_write_employee_does_not_auto_generate(self):
        self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so_other.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self.assertFalse(schedule.line_ids)
        schedule.write({"employee_id": self.emp_so.id})
        self.assertFalse(schedule.line_ids)
        self._generate_schedule_lines(schedule)
        self.assertEqual(len(schedule.line_ids), 3)


class TestRouteScheduleGenerateWizard(RouteManagementCommon):
    """Wizard-based schedule generation (rotation and weekly modes)."""

    def test_wizard_defaults_routes_from_employee(self):
        route = self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        wizard = self.GenerateWizard.create({"schedule_id": schedule.id})
        self.assertEqual(wizard.route_line_ids.mapped("route_id"), route)

    def test_weekly_pattern_allows_blank_days(self):
        route_mon = self._make_route(name="Mon %s" % self.suffix, employees=[self.emp_so])
        route_tue = self._make_route(name="Tue %s" % self.suffix, employees=[self.emp_so])
        route_wed = self._make_route(name="Wed %s" % self.suffix, employees=[self.emp_so])
        route_fri = self._make_route(name="Fri %s" % self.suffix, employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": date(2026, 8, 3),
            "date_end": date(2026, 8, 9),
        })
        wizard = self.GenerateWizard.create({
            "schedule_id": schedule.id,
            "generation_mode": "weekly",
            "mon_route_id": route_mon.id,
            "tue_route_id": route_tue.id,
            "wed_route_id": route_wed.id,
            "fri_route_id": route_fri.id,
        })
        wizard.action_generate()
        lines = schedule.line_ids.sorted("schedule_date")
        self.assertEqual(len(lines), 4)
        self.assertEqual(
            lines.mapped("schedule_date"),
            [date(2026, 8, 3), date(2026, 8, 4), date(2026, 8, 5), date(2026, 8, 7)],
        )
        self.assertEqual(lines[0].route_id, route_mon)
        self.assertEqual(lines[1].route_id, route_tue)
        self.assertEqual(lines[2].route_id, route_wed)
        self.assertEqual(lines[3].route_id, route_fri)

    def test_rotation_respects_custom_sequence(self):
        route1 = self._make_route(name="R1 %s" % self.suffix, employees=[self.emp_so])
        route2 = self._make_route(name="R2 %s" % self.suffix, employees=[self.emp_so])
        route3 = self._make_route(name="R3 %s" % self.suffix, employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": date(2026, 8, 4),
        })
        self._generate_schedule_lines(
            schedule,
            mode="rotation",
            routes=[route3, route1, route2],
        )
        lines = schedule.line_ids.sorted("schedule_date")
        self.assertEqual(
            [line.route_id for line in lines],
            [route3, route1, route2, route3],
        )

    def test_weekly_pattern_assigns_by_weekday(self):
        route_sat = self._make_route(name="Sat %s" % self.suffix, employees=[self.emp_so])
        route_mon = self._make_route(name="Mon %s" % self.suffix, employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        # Aug 1 2026 = Saturday, Aug 2 = Sunday, Aug 3 = Monday
        self._generate_schedule_lines(
            schedule,
            mode="weekly",
            weekly={5: route_sat, 0: route_mon},
        )
        lines = schedule.line_ids.sorted("schedule_date")
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0].schedule_date, date(2026, 8, 1))
        self.assertEqual(lines[0].route_id, route_sat)
        self.assertEqual(lines[1].schedule_date, date(2026, 8, 3))
        self.assertEqual(lines[1].route_id, route_mon)

    def test_inactive_routes_not_in_wizard_defaults(self):
        route = self._make_route(
            name="Validated %s" % self.suffix,
            employees=[self.emp_so],
        )
        route.write({"active": False})
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        wizard = self.GenerateWizard.create({"schedule_id": schedule.id})
        self.assertNotIn(route, wizard.route_line_ids.mapped("route_id"))

    def test_wizard_rejects_unassigned_route(self):
        self._make_route(employees=[self.emp_so])
        other_route = self._make_route(
            name="Other %s" % self.suffix,
            territory=self.territory_other,
            employees=[self.emp_so_other],
        )
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        wizard = self.GenerateWizard.create({
            "schedule_id": schedule.id,
            "generation_mode": "rotation",
            "route_line_ids": [
                (5, 0, 0),
                (0, 0, {"sequence": 10, "route_id": other_route.id}),
            ],
        })
        with self.assertRaises(UserError):
            wizard.action_generate()
        self.assertFalse(schedule.line_ids)


class TestRouteScheduleLineDelete(RouteManagementCommon):
    """Draft-only deletion of generated schedule lines."""

    def test_clear_all_lines_in_draft(self):
        self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self._generate_schedule_lines(schedule)
        self.assertEqual(len(schedule.line_ids), 3)
        schedule.action_clear_all_lines()
        self.assertFalse(schedule.line_ids)

    def test_delete_selected_line_in_draft(self):
        self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self._generate_schedule_lines(schedule)
        line = schedule.line_ids[0]
        line.unlink()
        self.assertEqual(len(schedule.line_ids), 2)

    def test_clear_all_lines_blocked_when_running(self):
        schedule = self._running_schedule(self.emp_so, self.date_start, self.date_end)
        with self.assertRaises(UserError):
            schedule.action_clear_all_lines()

    def test_cannot_start_after_clear_all(self):
        self._make_route(employees=[self.emp_so])
        schedule = self.Schedule.create({
            "employee_id": self.emp_so.id,
            "date_start": self.date_start,
            "date_end": self.date_end,
        })
        self._generate_schedule_lines(schedule)
        schedule.action_clear_all_lines()
        with self.assertRaises(UserError):
            schedule.action_start()