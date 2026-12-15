# -*- coding: utf-8 -*-
"""Remove metadata for the dropped route.schedule.generate.wizard.weekday model.

That transient model was replaced by mon_route_id … sun_route_id on the wizard.
Without this cleanup, module upgrade fails in ir.model._process_end with:
KeyError: 'route.schedule.generate.wizard.weekday'
"""

_REMOVED_MODEL = "route.schedule.generate.wizard.weekday"


def _delete_model_metadata(cr, model_name):
    cr.execute(
        """
        DELETE FROM ir_model_fields_selection
         WHERE field_id IN (
               SELECT id FROM ir_model_fields
                WHERE model = %s
           )
        """,
        (model_name,),
    )

    cr.execute(
        """
        DELETE FROM ir_model_relation
         WHERE model IN (
               SELECT id FROM ir_model
                WHERE model = %s
           )
        """,
        (model_name,),
    )

    cr.execute(
        """
        DELETE FROM ir_model_constraint
         WHERE model IN (
               SELECT id FROM ir_model
                WHERE model = %s
           )
        """,
        (model_name,),
    )

    cr.execute(
        "DELETE FROM ir_model_fields WHERE model = %s",
        (model_name,),
    )

    cr.execute(
        "DELETE FROM ir_model WHERE model = %s",
        (model_name,),
    )


def migrate(cr, version):
    if not version:
        return

    cr.execute(
        """
        DELETE FROM ir_model_access
         WHERE id IN (
               SELECT imd.res_id
                 FROM ir_model_data imd
                WHERE imd.module = 'route_management'
                  AND imd.model = 'ir.model.access'
                  AND imd.name LIKE 'access_route_schedule_generate_wizard_weekday%%'
           )
        """,
    )

    cr.execute(
        """
        DELETE FROM ir_model_data
         WHERE module = 'route_management'
           AND (
                model = %s
             OR (model = 'ir.model.access'
                 AND name LIKE 'access_route_schedule_generate_wizard_weekday%%')
           )
        """,
        (_REMOVED_MODEL,),
    )

    _delete_model_metadata(cr, _REMOVED_MODEL)

    cr.execute(
        "DROP TABLE IF EXISTS route_schedule_generate_wizard_weekday CASCADE"
    )
