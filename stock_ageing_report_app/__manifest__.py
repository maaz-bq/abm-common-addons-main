{
    'name' : 'Inventory and Stock Aging Report',
    'version' : '1.0.0',
    'category': 'Warehouse',
    'summary' : 'Inventory and Stock Aging Report for odoo v13',
    'description' : """
        Inventory and Stock Aging Report for odoo v13.
    """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends' : ['base','sale_management','purchase','stock'],
    'data': [
            'security/ir.model.access.csv',
            'wizard/stock_aging_report_view.xml',
            'report/stock_aging_report.xml',
            'report/stock_aging_report_template.xml',
            ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
