# -*- coding: utf-8 -*-
"""Drop global hr.employee record rules; roster uses context-scoped search instead."""

_RULES = (
    "rule_hr_employee_route_manager",
    "rule_hr_employee_route_admin",
)


def migrate(cr, version):
    if not version:
        return

    for xmlid in _RULES:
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
        (list(_RULES),),
    )
