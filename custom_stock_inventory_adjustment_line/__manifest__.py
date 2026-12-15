{
    'name': 'Custom Stock Inventory Line Open',
    'version': '1.0.0',
    'category': 'Warehouse',
    'sequence': 1,
    'summary': 'Custom Stock Inventory Line Open for Odoo v13',
    'description': """Custom Stock Inventory Line Open for Odoo v13""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['stock'],
    'data': [
        "views/assets.xml",
        "views/inherited_stock_inventory_inherit_custom_stock_adjustment_line_views.xml",
    ],
    'installable': True,
    'application': False,
}

