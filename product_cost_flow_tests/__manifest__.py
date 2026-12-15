# -*- coding: utf-8 -*-
{
    'name': 'Product Cost Flow Tests',
    'version': '13.0.1.0.0',
    'category': 'Hidden',
    'summary': 'Regression tests for purchase receipt, other-cost apply, material conversion and MO cost flows',
    'description': """
Test-only module. Install with --test-enable to run the product cost flow suite.

Covers:
  - purchase receipt (full)
  - partial purchase receipt
  - other cost apply
  - material conversion other-cost dilution
  - manufacturing order other-cost averaging
  - pure formula checks

See SOP.md in this module for a user-friendly guide:
formulas, what each test expects, and how to troubleshoot failures.
    """,
    'author': 'ABM Engineering',
    'license': 'LGPL-3',
    'depends': [
        'stock_account',
        'purchase_stock',
        'mrp',
        'custom_stock',
        'bquick_product_price_history',
        'custom_purchase_order_lc',
        'custom_manufacture_order',
        'custom_product_common',
    ],
    'data': [],
    'installable': True,
    'application': False,
    'auto_install': False,
}
