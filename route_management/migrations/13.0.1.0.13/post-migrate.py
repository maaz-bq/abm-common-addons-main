# -*- coding: utf-8 -*-
"""Remove global hr.employee ACL/rules; SO scope stays on route.schedule only."""

_OBSOLETE_RULES = (
    "rule_hr_employee_route_manager",
    "rule_hr_employee_route_admin",
)

_OBSOLETE_ACLS = (
    "access_hr_employee_route_manager",
    "access_hr_employee_route_admin",
)


def migrate(cr, version):
    if not version:
        return

    for xmlid in _OBSOLETE_RULES:
        cr.execute(
            """
            DELETE FROM ir_rule
             WHERE id IN (
                   SELECT res_id FROM ir_model_data
                    WHERE module = 'route_management'
                      AND model = 'ir.rule'
                      AND name = %s
               )
            """,
            (xmlid,),
        )
    cr.execute(
        """
        DELETE FROM ir_model_data
         WHERE module = 'route_management'
           AND model = 'ir.rule'
           AND name = ANY(%s)
        """,
        (list(_OBSOLETE_RULES),),
    )

    for xmlid in _OBSOLETE_ACLS:
        cr.execute(
            """
            DELETE FROM ir_model_access
             WHERE id IN (
                   SELECT res_id FROM ir_model_data
                    WHERE module = 'route_management'
                      AND model = 'ir.model.access'
                      AND name = %s
               )
            """,
            (xmlid,),
        )
    cr.execute(
        """
        DELETE FROM ir_model_data
         WHERE module = 'route_management'
           AND model = 'ir.model.access'
           AND name = ANY(%s)
        """,
        (list(_OBSOLETE_ACLS),),
    )
