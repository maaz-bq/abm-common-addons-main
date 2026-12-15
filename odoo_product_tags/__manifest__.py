# -*- coding: utf-8 -*-
{
    'name': 'Odoo Product Tags',
    'version': '13.0.1.0.1',
    'summary': 'Manage products using colored tags',
    'category': 'Inventory',
    'description': """
        Manage products easily using tags, default tags on new products,
        and bulk tag assignment from the product list.
    """,
    'author': 'Cybrosys Techno Solutions',
    'company': 'Cybrosys Techno Solutions',
    'maintainer': 'Cybrosys Techno Solutions',
    'website': 'https://www.cybrosys.com',
    'depends': ['sale_management', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'views/product_tags_views.xml',
        'views/product_template_views.xml',
        'views/res_config_settings_views.xml',
        'wizard/wizard.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
    'application': True,
}
