# -*- coding: utf-8 -*-
"""Purge SVL gap xmlids/metadata from custom_stock_valuation_report (moved to custom_cost_gap_tools).

Does not DELETE ir.model rows (avoids ir_model_relation FK violations); install
custom_cost_gap_tools so the same model names stay registered during upgrade.
"""

GAP_MODELS = (
    'stock.svl.physical.gap.wizard',
    'stock.svl.physical.gap.snapshot.line',
    'stock.svl.physical.gap.history.line',
    'stock.svl.physical.gap.daily.flow.line',
    'stock.svl.physical.gap.category.line',
    'stock.svl.physical.gap.svl.event.line',
)

OLD_MODULE = 'custom_stock_valuation_report'


def migrate(cr, version):
    cr.execute(
        "SELECT id FROM ir_model WHERE model IN %s",
        (GAP_MODELS,),
    )
    model_ids = [r[0] for r in cr.fetchall()]

    if model_ids:
        cr.execute(
            "DELETE FROM ir_model_relation WHERE model IN %s",
            (tuple(model_ids),),
        )
        cr.execute(
            """
            DELETE FROM ir_model_fields_selection
            WHERE field_id IN (
                SELECT id FROM ir_model_fields WHERE model IN %s
            )
            """,
            (GAP_MODELS,),
        )
        cr.execute(
            "DELETE FROM ir_model_fields WHERE model IN %s",
            (GAP_MODELS,),
        )
        cr.execute(
            "DELETE FROM ir_model_access WHERE model_id IN %s",
            (tuple(model_ids),),
        )
        cr.execute(
            "DELETE FROM ir_ui_view WHERE model IN %s",
            (GAP_MODELS,),
        )
        cr.execute(
            """
            DELETE FROM ir_model_data
            WHERE module = %s
              AND (
                model IN %s
                OR (model = 'ir.model' AND res_id IN %s)
                OR name LIKE 'stock_svl%%'
                OR name LIKE 'access_stock_svl%%'
                OR name LIKE 'menu_stock_svl%%'
                OR name LIKE 'menu_svl%%'
                OR name LIKE 'action_svl%%'
                OR name LIKE 'action_stock_svl%%'
                OR name IN ('channel_server_action', 'job_function_product_svl_realign_batch')
              )
            """,
            (OLD_MODULE, GAP_MODELS, tuple(model_ids)),
        )
    else:
        _purge_xmlids(cr)


def _purge_xmlids(cr):
    cr.execute(
        """
        DELETE FROM ir_model_data
        WHERE module = %s
          AND (
            name LIKE 'stock_svl%%'
            OR name LIKE 'access_stock_svl%%'
            OR name LIKE 'menu_stock_svl%%'
            OR name LIKE 'menu_svl%%'
            OR name LIKE 'action_svl%%'
            OR name LIKE 'action_stock_svl%%'
            OR name IN ('channel_server_action', 'job_function_product_svl_realign_batch')
          )
        """,
        (OLD_MODULE,),
    )