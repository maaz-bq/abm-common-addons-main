# -*- coding: utf-8 -*-

{
    'name': 'Custom Vendor',
    'version': '1.0.0',
    'category': 'Operations/Requisition',
    'sequence': 1,
    'summary': 'Custom Vendor for Odoo v13',
    'description': """Custom Vendor for Odoo v13""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['purchase'],
    'data': [
        'security/ir.model.access.csv',
        #'views/code_sequence_views.xml',
        'views/business_type_setting_views.xml',
        'views/res_partner_inherit_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
