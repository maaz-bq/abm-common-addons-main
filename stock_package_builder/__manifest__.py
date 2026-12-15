# -*- coding: utf-8 -*-
{
    'name': 'Stock Package Builder',
    'version': '13.0.1.0.15',
    'category': 'Inventory',
    'summary': 'Build packages by scanning serials without a transfer',
    'description': """
        Create stock.quant.package records and add or remove serial-tracked
        products by barcode scan. Stock stays at the packing location until
        a later transfer picks the package or individual serials.
    """,
    'author': 'ABM',
    'license': 'LGPL-3',
    'depends': ['stock', 'barcodes', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'wizard/stock_generate_package_views.xml',
        'views/stock_quant_package_views.xml',
        'views/assets.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
