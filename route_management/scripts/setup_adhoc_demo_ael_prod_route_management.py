# -*- coding: utf-8 -*-
"""One-shot demo data for adhoc / route-add manual testing on ael_prod_route_management.

Run:
  odoo-bin shell -c ... -d ael_prod_route_management < setup_adhoc_demo_ael_prod_route_management.py

Or paste the body of main(env) into an odoo shell session.
"""
from datetime import date

MARKER = "ROUTE_ADHOC_DEMO_V1"


def main(env):
    env = env(user=env.ref("base.user_admin").id)
    today = date.today()
    Partner = env["res.partner"]
    Route = env["route.route"]
    RoutePoint = env["route.point"]
    Schedule = env["route.schedule"]
    GenerateWizard = env["route.schedule.generate.wizard"]
    ICP = env["ir.config_parameter"].sudo()

    so_user = env["res.users"].search([("login", "=", "ict02@greendotbd.com")], limit=1)
    if not so_user:
        raise SystemExit("SO user ict02@greendotbd.com not found")
    route_user_group = env.ref("route_management.group_route_management_user")
    if route_user_group not in so_user.groups_id:
        so_user.write({"groups_id": [(4, route_user_group.id)]})
    emp = env["hr.employee"].search([("user_id", "=", so_user.id)], limit=1)
    if not emp:
        raise SystemExit("No hr.employee for user %s" % so_user.id)

    mgr_user = env["res.users"].search([("login", "=", "route_demo_manager")], limit=1)
    territory = env["sale.territory"].search([("so_employee_id", "=", emp.id)], limit=1)
    if not territory:
        raise SystemExit("No sale.territory with so_employee_id=%s" % emp.id)

    route = Route.search([
        ("name", "=", "RM-ADHOC-DEMO-Sirajganj"),
    ], limit=1)
    if not route:
        route = Route.create({
            "name": "RM-ADHOC-DEMO-Sirajganj",
            "sale_territory_id": territory.id,
            "start_latitude": 24.0,
            "start_longitude": 89.0,
        })
        route.action_validate()
        route.write({"employee_ids": [(6, 0, [emp.id])]})

    def _customer(name, mobile, draft=False, lat=24.05, lon=89.72):
        existing = Partner.search([
            ("comment", "=", "%s:%s" % (MARKER, name)),
        ], limit=1)
        if existing:
            return existing
        vals = {
            "name": name,
            "mobile": mobile,
            "comment": "%s:%s" % (MARKER, name),
            "customer_rank": 1,
            "customer_latitude": lat,
            "customer_longitude": lon,
            "sale_territory_id": territory.id,
            "sale_area_id": territory.sale_area_id.id,
            "sale_region_id": territory.sale_region_id.id,
            "sale_division_id": territory.sale_division_id.id,
            "sale_cluster_id": territory.sale_cluster_id.id,
            "country_id": territory.country_id.id,
        }
        if "is_from_mobile" in Partner._fields:
            vals["is_from_mobile"] = bool(draft)
        if "state" in Partner._fields:
            vals["state"] = "draft"
        partner = Partner.create(vals)
        if not draft and "action_verify" in partner._fields:
            partner.action_verify()
        elif not draft and "state" in Partner._fields:
            partner.write({"state": "approved"})
        return partner

    on_route_a = _customer(
        "RM Adhoc Demo On-Route A",
        "01799001001",
        draft=False,
    )
    on_route_b = _customer(
        "RM Adhoc Demo On-Route B",
        "01799001002",
        draft=False,
    )
    new_mobile_1 = _customer(
        "RM Adhoc Demo New Mobile 1",
        "01799002001",
        draft=True,
    )
    new_mobile_2 = _customer(
        "RM Adhoc Demo New Mobile 2",
        "01799002002",
        draft=True,
    )
    out_route_1 = _customer(
        "RM Adhoc Demo Out-Route 1",
        "01799003001",
        draft=False,
    )
    out_route_2 = _customer(
        "RM Adhoc Demo Out-Route 2",
        "01799003002",
        draft=False,
    )
    out_route_3 = _customer(
        "RM Adhoc Demo Out-Route 3",
        "01799003003",
        draft=False,
    )

    for seq, partner in enumerate([on_route_a, on_route_b], start=1):
        if not RoutePoint.search([
            ("route_id", "=", route.id),
            ("partner_id", "=", partner.id),
        ], limit=1):
            RoutePoint.create({
                "route_id": route.id,
                "partner_id": partner.id,
                "sequence": seq * 10,
            })

    schedule = Schedule.search([
        ("name", "=", "RM-ADHOC-DEMO-SCH"),
        ("employee_id", "=", emp.id),
    ], limit=1)
    if not schedule:
        schedule = Schedule.create({
            "name": "RM-ADHOC-DEMO-SCH",
            "employee_id": emp.id,
            "date_start": today,
            "date_end": today,
        })
        wizard = GenerateWizard.create({
            "schedule_id": schedule.id,
            "generation_mode": "rotation",
            "route_line_ids": [(0, 0, {"sequence": 10, "route_id": route.id})],
        })
        wizard.action_generate()
    if schedule.state != "running":
        if schedule.state == "draft":
            schedule.action_start()
        else:
            schedule.write({"state": "draft"})
            schedule.action_start()

    line = schedule.line_ids.filtered(lambda l: l.schedule_date == today)[:1]
    if not line:
        raise SystemExit("No schedule line for today on demo schedule")

    manifest = {
        "marker": MARKER,
        "visit_date": str(today),
        "so_user_id": so_user.id,
        "so_user_login": so_user.login,
        "so_employee_id": emp.id,
        "manager_user_id": mgr_user.id if mgr_user else env.ref("base.user_admin").id,
        "manager_login": mgr_user.login if mgr_user else "admin",
        "schedule_id": schedule.id,
        "schedule_name": schedule.name,
        "schedule_line_id": line.id,
        "route_id": route.id,
        "route_name": route.name,
        "partners": {
            "on_route_a": on_route_a.id,
            "on_route_b": on_route_b.id,
            "new_mobile_1": new_mobile_1.id,
            "new_mobile_2": new_mobile_2.id,
            "out_route_1": out_route_1.id,
            "out_route_2": out_route_2.id,
            "out_route_3": out_route_3.id,
        },
    }
    ICP.set_param("route_management.adhoc_demo_manifest", repr(manifest))
    env.cr.commit()
    print("ROUTE_ADHOC_DEMO_MANIFEST")
    for k, v in sorted(manifest.items()):
        if k != "partners":
            print("  %s: %s" % (k, v))
    print("  partners:")
    for k, v in manifest["partners"].items():
        print("    %s: %s" % (k, v))
    return manifest


if __name__ == "__main__":
    main(env)
