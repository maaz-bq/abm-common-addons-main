# -*- coding: utf-8 -*-
{
    'name': 'Stock Barcode Manual Serial',
    'version': '13.0.1.0.38',
    'category': 'Inventory',
    'summary': 'Manual serial/lot scanning in the warehouse Barcode app',
    'description': """
        Manual serial assignment on operation types: Internal Transfer, Delivery,
        and Receipt. Internal/Delivery scan existing serials from source stock;
        Receipt scans new serial labels. Automatic mode is unchanged.
    """,
    'author': 'ABM',
    'license': 'LGPL-3',
    'depends': ['stock_barcode', 'stock', 'lot_serial_traceability'],
    'data': [
        'wizard/stock_manual_untracked_transfer_views.xml',
        'views/stock_picking_type_views.xml',
        'views/assets.xml',
    ],
    'qweb': [
        'static/src/xml/barcode_lines_templates.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
