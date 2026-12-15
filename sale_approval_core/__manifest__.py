{
    'name': 'Sale Approval Core',
    'version': '13.0.1.0.2',
    'category': 'Sales',
    'summary': 'RSM/AGM approval states, groups, and edit policy for sale orders',
    'author': 'Binary Quest Limited',
    'depends': [
        'sale',
        'web',
        'sales_security',
        'sales_zone',
        'sales_designation',
    ],
    'data': [
        'security/sale_approval_groups.xml',
        'security/ir.model.access.csv',
        'security/sale_order_support_rules.xml',
        'views/assets.xml',
        'views/sale_order_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
