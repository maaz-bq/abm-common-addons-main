{
    'name': 'Cash Sale Fast Track',
    'version': '13.0.1.0.0',
    'category': 'Sales',
    'summary': 'Bypass approval pipeline for cash sales with no customer receivable',
    'author': 'Binary Quest Limited',
    'depends': [
        'custom_sale',
        'sale_approval_agm',
    ],
    'data': [
        'security/groups.xml',
        'views/sale_order_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
