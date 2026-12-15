# -*- coding: utf-8 -*-
"""Shared fixtures for the ``route_management`` test suite.

Builds a sales-zone hierarchy with designated employees (ASM / SO),
customers with geo coordinates, and helpers to create routes as an
unrestricted (admin) user.
"""
import uuid
from datetime import date

from odoo.tests.common import SavepointCase


class RouteManagementCommon(SavepointCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Job = cls.env["hr.job"]
        cls.Employee = cls.env["hr.employee"]
        cls.User = cls.env["res.users"]
        cls.Partner = cls.env["res.partner"]
        cls.Cluster = cls.env["sale.cluster"]
        cls.Division = cls.env["sale.division"]
        cls.Region = cls.env["sale.region"]
        cls.Area = cls.env["sale.area"]
        cls.Territory = cls.env["sale.territory"]
        cls.Route = cls.env["route.route"]
        cls.RoutePoint = cls.env["route.point"]
        cls.Schedule = cls.env["route.schedule"]
        cls.ScheduleLine = cls.env["route.schedule.line"]
        cls.AddWizard = cls.env["route.add.customers.wizard"]
        cls.GenerateWizard = cls.env["route.schedule.generate.wizard"]

        cls.suffix = uuid.uuid4().hex[:8].upper()
        cls.country = cls.env["res.country"].search([], limit=1)

        cls.job_asm = cls.Job.create({"name": "ASM %s" % cls.suffix})
        cls.job_agm = cls.Job.create({"name": "AGM %s" % cls.suffix})
        cls.job_so = cls.Job.create({"name": "SO %s" % cls.suffix})

        cls.emp_agm = cls.Employee.create({
            "name": "AGM Employee %s" % cls.suffix,
            "job_id": cls.job_agm.id,
        })
        cls.emp_asm = cls.Employee.create({
            "name": "ASM Employee %s" % cls.suffix,
            "job_id": cls.job_asm.id,
        })
        cls.emp_so = cls.Employee.create({
            "name": "SO Employee %s" % cls.suffix,
            "job_id": cls.job_so.id,
        })
        cls.emp_so_other = cls.Employee.create({
            "name": "SO Other %s" % cls.suffix,
            "job_id": cls.job_so.id,
        })

        cls.cluster = cls.Cluster.create({
            "name": "Cluster %s" % cls.suffix,
            "country_id": cls.country.id,
            "agm_employee_id": cls.emp_agm.id,
        })
        cls.cluster_other = cls.Cluster.create({
            "name": "Cluster Other %s" % cls.suffix,
            "country_id": cls.country.id,
        })
        cls.division = cls.Division.create({
            "name": "Division %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
        })
        cls.region = cls.Region.create({
            "name": "Region %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
        })
        cls.area = cls.Area.create({
            "name": "Area %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
            "asm_employee_id": cls.emp_asm.id,
        })
        cls.area_other = cls.Area.create({
            "name": "Area Other %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
        })
        cls.territory = cls.Territory.create({
            "name": "Territory %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
            "sale_area_id": cls.area.id,
            "so_employee_id": cls.emp_so.id,
        })
        cls.territory_other = cls.Territory.create({
            "name": "Territory Other %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster.id,
            "sale_division_id": cls.division.id,
            "sale_region_id": cls.region.id,
            "sale_area_id": cls.area_other.id,
            "so_employee_id": cls.emp_so_other.id,
        })
        cls.division_other = cls.Division.create({
            "name": "Division Other %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster_other.id,
        })
        cls.region_other = cls.Region.create({
            "name": "Region Other %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster_other.id,
            "sale_division_id": cls.division_other.id,
        })
        cls.area_cluster_other = cls.Area.create({
            "name": "Area Cluster Other %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster_other.id,
            "sale_division_id": cls.division_other.id,
            "sale_region_id": cls.region_other.id,
        })
        cls.territory_cluster_other = cls.Territory.create({
            "name": "Territory Cluster Other %s" % cls.suffix,
            "country_id": cls.country.id,
            "sale_cluster_id": cls.cluster_other.id,
            "sale_division_id": cls.division_other.id,
            "sale_region_id": cls.region_other.id,
            "sale_area_id": cls.area_cluster_other.id,
        })

        # Start near Dhaka; partners at increasing distance.
        cls.start_lat = 23.8103
        cls.start_lon = 90.4125

        cls.partner_near = cls._make_customer(
            "Near", 23.8150, 90.4150, cls.territory,
        )
        cls.partner_mid = cls._make_customer(
            "Mid", 23.8500, 90.4500, cls.territory,
        )
        cls.partner_far = cls._make_customer(
            "Far", 24.0000, 90.6000, cls.territory,
        )
        cls.partner_no_geo = cls._make_customer(
            "NoGeo", 0.0, 0.0, cls.territory,
        )
        cls.partner_other_territory = cls._make_customer(
            "OtherTerr", 23.8200, 90.4200, cls.territory_other,
        )

        cls.group_user = cls.env.ref(
            "route_management.group_route_management_user"
        )
        cls.group_manager = cls.env.ref(
            "route_management.group_route_management_manager"
        )
        cls.group_admin = cls.env.ref(
            "route_management.group_route_management_admin"
        )
        # Zone models in this DB are ACL'd to Inventory (and Sales) groups.
        cls.group_sale_user = cls.env.ref("sales_team.group_sale_salesman")
        cls.group_stock_user = cls.env.ref("stock.group_stock_user")

        cls.user_asm = cls._make_user(
            "asm",
            cls.emp_asm,
            [cls.group_manager, cls.group_sale_user, cls.group_stock_user],
        )
        cls.user_agm = cls._make_user(
            "agm",
            cls.emp_agm,
            [cls.group_manager, cls.group_sale_user, cls.group_stock_user],
        )
        cls.user_so = cls._make_user(
            "so",
            cls.emp_so,
            [cls.group_user, cls.group_sale_user, cls.group_stock_user],
        )

        cls.date_start = date(2026, 8, 1)
        cls.date_end = date(2026, 8, 3)

    @classmethod
    def _make_customer(cls, label, lat, lon, territory):
        vals = {
            "name": "Customer %s %s" % (label, cls.suffix),
            "partner_code": "DC-%s-%s" % (label, cls.suffix),
            "customer_latitude": lat,
            "customer_longitude": lon,
            "sale_cluster_id": territory.sale_cluster_id.id,
            "sale_division_id": territory.sale_division_id.id,
            "sale_region_id": territory.sale_region_id.id,
            "sale_area_id": territory.sale_area_id.id,
            "sale_territory_id": territory.id,
            "country_id": territory.country_id.id,
        }
        # Odoo 13 stock uses ``customer``; some custom stacks replace it
        # with ``customer_rank`` (as on this AEL DB).
        if "customer_rank" in cls.Partner._fields:
            vals["customer_rank"] = 1
        elif "customer" in cls.Partner._fields:
            vals["customer"] = True
        if "mobile_customer_type" in cls.Partner._fields:
            vals["mobile_customer_type"] = "retail"
        return cls.Partner.create(vals)

    @classmethod
    def _make_user(cls, label, employee, groups):
        login = "route_%s_%s" % (label, cls.suffix.lower())
        user = cls.User.create({
            "name": "User %s %s" % (label.upper(), cls.suffix),
            "login": login,
            "email": "%s@example.com" % login,
            "groups_id": [(6, 0, [g.id for g in groups])],
        })
        employee.user_id = user.id
        return user

    @classmethod
    def _make_route(cls, name=None, territory=None, employees=None, **extra):
        territory = territory or cls.territory
        vals = {
            "name": name or "Route %s" % cls.suffix,
            "sale_territory_id": territory.id,
            "start_latitude": cls.start_lat,
            "start_longitude": cls.start_lon,
        }
        vals.update(extra)
        route = cls.Route.create(vals)
        if employees is not None:
            route.action_validate()
            route.write({"employee_ids": [(6, 0, [e.id for e in employees])]})
        return route

    @classmethod
    def _generate_schedule_lines(cls, schedule, mode="rotation", routes=None, weekly=None):
        """Generate schedule lines through the wizard backend (no UI)."""
        wizard = cls.GenerateWizard.create({
            "schedule_id": schedule.id,
            "generation_mode": mode,
        })
        if mode == "rotation" and routes is not None:
            wizard.write({
                "route_line_ids": [(5, 0, 0)] + [
                    (0, 0, {"sequence": (index + 1) * 10, "route_id": route.id})
                    for index, route in enumerate(routes)
                ],
            })
        elif mode == "weekly" and weekly is not None:
            field_names = [
                "mon_route_id",
                "tue_route_id",
                "wed_route_id",
                "thu_route_id",
                "fri_route_id",
                "sat_route_id",
                "sun_route_id",
            ]
            vals = {}
            for weekday, route in weekly.items():
                vals[field_names[weekday]] = route.id
            wizard.write(vals)
        wizard.action_generate()
        return schedule

    @classmethod
    def _running_schedule(cls, employee, date_start, date_end):
        schedule = cls.Schedule.create({
            "employee_id": employee.id,
            "date_start": date_start,
            "date_end": date_end,
        })
        cls._generate_schedule_lines(schedule)
        schedule.action_start()
        return schedule
