# -*- coding: utf-8 -*-

{
    'name': "Barcode Input",
    'summary': "Dedicated page for barcode scanner input",
    'description': """
        Provides a standalone fullscreen page where barcode scanner input is captured
        and sent to the backend. Each scan is processed by a controller; you can extend
        the logic (e.g. product/lot lookup, open form) as needed.
    """,
    'category': 'Tools',
    'version': '13.0.1.0.0',
    'depends': ['barcodes', 'web', 'lot_serial_traceability', 'stock', 'mrp'],
    'data': [
        'views/barcode_input_views.xml',
        'views/barcode_input_assets.xml',
    ],
    'qweb': [
        'static/src/xml/barcode_input_templates.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
