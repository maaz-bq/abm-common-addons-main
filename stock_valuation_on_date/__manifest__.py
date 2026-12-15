{
    'name': 'Stock Inventory Valuation Report On Particular Date',
    'version': '1.0.0',
    'category': 'stock',
    'summary': 'Past Date Stock With Valuation Report in XLS/PDF',
    'description': """
Stock Inventory Valuation Report On Particular Date for odoo v13
""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['stock_account'],
    'data': [
        'security/stock_valuation_security.xml',
        'security/ir.model.access.csv',
        'wizard/stock_valuation.xml',
        'views/stock_valuation_menu.xml',
        'views/stock_valuation_template.xml'
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
