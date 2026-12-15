# -*- coding: utf-8 -*-
"""Clean up legacy user route ACL/rules and grant admin group to existing managers."""

_OBSOLETE_RULES = (
    "rule_route_route_user",
    "rule_route_point_user",
)

_OBSOLETE_ACLS = (
    "access_route_route_user",
    "access_route_point_user",
    "access_route_add_customers_wizard_user",
    "access_route_schedule_generate_wizard_user",
    "access_route_schedule_generate_wizard_route_user",
    "access_route_schedule_generate_wizard_route_line_user",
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

    # Users who had unrestricted manager access keep it via the new admin group.
    cr.execute(
        """
        INSERT INTO res_groups_users_rel (gid, uid)
        SELECT admin_g.id, rel.uid
          FROM res_groups_users_rel rel
          JOIN ir_model_data mgr_imd
            ON mgr_imd.module = 'route_management'
           AND mgr_imd.model = 'res.groups'
           AND mgr_imd.name = 'group_route_management_manager'
          JOIN res_groups mgr_g ON mgr_g.id = mgr_imd.res_id
          JOIN ir_model_data admin_imd
            ON admin_imd.module = 'route_management'
           AND admin_imd.model = 'res.groups'
           AND admin_imd.name = 'group_route_management_admin'
          JOIN res_groups admin_g ON admin_g.id = admin_imd.res_id
         WHERE rel.gid = mgr_g.id
        ON CONFLICT DO NOTHING
        """
    )
