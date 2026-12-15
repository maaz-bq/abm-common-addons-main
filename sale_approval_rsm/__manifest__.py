{
    'name': 'Sale Approval RSM',
    'version': '13.0.1.0.1',
    'category': 'Sales',
    'summary': 'RSM approval step for sale orders',
    'author': 'Binary Quest Limited',
    'depends': ['sale_approval_core'],
    'data': [
        'security/sale_order_rules.xml',
        'views/sale_order_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
