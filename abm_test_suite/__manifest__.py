# -*- coding: utf-8 -*-
{
    'name': 'ABM Test Suite',
    'version': '13.0.1.0.0',
    'category': 'Hidden',
    'summary': 'Regression tests for ABM sales, purchase, MRP and related workflows',
    'description': """
Test-only module. Install with --test-enable to run the ABM regression suites.

Current coverage:
  - Sales order confirm, reservation, delivery, partial/backorder, returns,
    auto-invoice, stock valuation journals, service lines, guard rails.
  - Multilevel sale order approval: ACL/record-rule contract, workflow,
    zone visibility, and edit-access guards (RSM / AGM / Audit / Accounting).
  - GM credit approval: credit exception request/approve/reject and pipeline
    integration with AGM approval when credit checks fail.

Future: purchase, MRP, and other workflow suites under the same module.

See docs/README.md for workflow guides, scenarios, troubleshooting, and gaps.
    """,
    'author': 'ABM Engineering',
    'license': 'LGPL-3',
    'depends': [
        'sale_stock',
        'stock_account',
        'custom_sale',
        'custom_stock',
        'custom_product_common',
        'custom_common_settings',
        'zb_partner_approve',
        'stock_barcode_manual_serial',
        'sale_approval_core',
        'sale_approval_rsm',
        'sale_approval_agm',
        'sale_multilevel_approval',
        'sales_security',
        'sales_designation',
        'gm_credit_approval',
    ],
    'data': [],
    'installable': True,
    'application': False,
    'auto_install': False,
}
