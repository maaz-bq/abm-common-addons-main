{
    'name': "Multiple Invoice Payment",
    'version': '1.0.1',
    'category': 'Accounting/Accounting',
    'sequence': 1,
    'summary': """Multiple Invoice Payment for Odoo v13""",
    'description': """Multiple Invoice Payment for Odoo v13""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['account', 'custom_account_day_book', 'ssl_sms_gateway'],
    'data': [
        'security/ir.model.access.csv',
        'views/account_payment_register.xml',
        'views/account_payment_multi_invoice.xml',
        'views/inherited_res_partner_inherit_customer_payment.xml',
        # 'reports/inherited_report_payment_receipt_templates_inherit_custom_account_day_book.xml'
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}

