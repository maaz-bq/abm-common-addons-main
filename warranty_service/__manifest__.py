# -*- coding: utf-8 -*-
{
    'name': 'Warranty Service',
    'version': '13.0.4.0.3',
    'category': 'Inventory',
    'summary': 'Warranty policies, HRMS delivery push, and return cancel signals',
    'description': """
        Warranty Service — Odoo 13 ERP side (WBL / AEL / GDL).

        SOP coverage:
        - warranty.policy master data with conversion-standard component rules (§1–§2)
        - Intercompany partner flag for WBL / AEL / GDL (§0, §7)
        - Sale delivery validated → HRMS push with policy snapshot + serials (§3)
        - Sale return validated → HRMS cancel signal (§4)
        - Push audit log with retry
        - Asynchronous HRMS push via queue_job (S2S Peer batch to HRMS)
    """,
    'author': 'ABM',
    'license': 'LGPL-3',
    'depends': [
        'stock',
        'sale_stock',
        'lot_serial_traceability',
        'queue_job',
        'warranty_sync_send',
    ],
    'data': [
        'data/warranty_sequences.xml',
        'data/queue_job_function_data.xml',
        'data/warranty_config_data.xml',
        'security/ir.model.access.csv',
        'views/res_partner_views.xml',
        'views/warranty_config_views.xml',
        'views/warranty_policy_views.xml',
        'views/warranty_push_log_views.xml',
        'views/stock_picking_views.xml',
        'views/warranty_menu_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
