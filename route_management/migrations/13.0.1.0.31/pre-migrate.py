# -*- coding: utf-8 -*-
"""Allow the same customer more than once on a schedule day (ad-hoc visits)."""


def migrate(cr, version):
    cr.execute(
        """
        SELECT 1
        FROM information_schema.table_constraints
        WHERE table_name = 'route_schedule_visit'
          AND constraint_name = 'route_schedule_visit_schedule_line_partner_uniq'
        """
    )
    if not cr.fetchone():
        return
    cr.execute(
        "ALTER TABLE route_schedule_visit "
        "DROP CONSTRAINT route_schedule_visit_schedule_line_partner_uniq"
    )
