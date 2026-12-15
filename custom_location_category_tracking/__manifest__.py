# -*- coding: utf-8 -*-
{
    'name': 'Location Category Tracking',
    'version': '1.0.0',
    'category': 'Sale',
    'summary': 'Location Category Tracking for Odoo v13',
    'description': """Location Category Tracking for Odoo v13""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['custom_stock', 'sale'],
    'data': [
        'security/ir.model.access.csv',
        'views/location_category_tracking_view.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': False,
}