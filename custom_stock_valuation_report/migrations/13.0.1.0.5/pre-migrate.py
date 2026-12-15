# -*- coding: utf-8 -*-
"""Drop SVL gap tooling metadata before Python models are removed from this module.

Without this, upgrading only custom_stock_valuation_report fails in ir.model.data
_process_end with KeyError on stock.svl.physical.gap.* when custom_cost_gap_tools
is not installed yet.

Preferred order: install custom_cost_gap_tools, then upgrade custom_stock_valuation_report.
This migration still makes upgrade-only safe.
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
    if not model_ids:
        _purge_xmlids(cr)
        return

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

    cr.execute(
        "DELETE FROM ir_model_relation WHERE model IN %s",
        (tuple(model_ids),),
    )

    _purge_xmlids(cr)


def _purge_xmlids(cr):
    """Remove leftover xmlids even when ir.model rows are already gone."""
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