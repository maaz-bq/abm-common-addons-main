{
    'name': 'Sale Approval AGM',
    'version': '13.0.1.0.1',
    'category': 'Sales',
    'summary': 'AGM (Manager) approval step and Audit handoff for sale orders',
    'author': 'Binary Quest Limited',
    'depends': [
        'sale_approval_rsm',
        'sale_multilevel_approval',
    ],
    'data': [
        'security/sale_order_rules.xml',
        'views/sale_order_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
