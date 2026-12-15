{
    'name': 'Customer Pricelist Mapping',
    'version': '1.0.0',
    'category': 'Tools',
    'sequence': 30,
    'summary': 'Customer Pricelist Mapping for Odoo v13',
    'description': """Customer Pricelist Mapping for Odoo v13""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': "https://ogroni.net/",
    'depends': ['sms', 'sale', 'purchase', 'stock'],
    'data': [
        'security/ir.model.access.csv',
        # 'views/customer_type_views.xml',
        'views/customer_pricelist_mapping_views.xml',
    ],
    'installable': True,
    'auto_install': True,
}


