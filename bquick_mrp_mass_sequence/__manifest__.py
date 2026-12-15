# -*- coding: utf-8 -*-
{
    'name': 'BQuick MRP Mass Sequence',
    'version': '13.0.1.0.0',
    'category': 'Manufacturing',
    'summary': 'Mass serial number assignment for MRP finished products',
    'description': """
        This module allows mass assignment of serial numbers to finished products
        in Manufacturing Orders through a wizard interface.
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': ['mrp', 'stock'],
    'data': [
        'security/ir.model.access.csv',
        'views/mrp_production_views.xml',
        'wizards/mass_serial_wizard_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}