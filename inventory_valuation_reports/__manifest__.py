{
    'name': 'Real time Stock Inventory Valuation Report (PDF/EXCEL)',
    'version': '1.0.0',
    'category': 'Warehouse',
    'summary': 'Real time Stock Inventory Valuation Report for odoo v13',
    'description': """"" Real time Stock Inventory Valuation Report for odoo v13 """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['stock','sale','account','purchase','sale_stock'],
    'data': [
        'views/sales_daybook_report_product_category_wizard.xml',
        'views/report_pdf.xml',
        'views/inventory_valuation_detail_template.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}


