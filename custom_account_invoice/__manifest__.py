{
    'name': 'Custom Account Invoice',
    'version': '1.0.0',
    'category': 'Invoicing',
    'sequence': 1,
    'summary': 'Custom Account for Odoo v13',
    'description': """Custom Account for Odoo v13""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['account', 'custom_common_settings', 'custom_sale'],
    'data': [
        'security/security.xml',
        'views/account_move_inherit_views.xml',
        'views/inherited_account_payment_inherit_invoice.xml',
        'views/inherited_invoice_report_inherit_custom_account_invoice.xml'
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
