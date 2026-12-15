{
    'name': 'GM Credit Approval',
    'version': '13.0.1.0.1',
    'category': 'Sales',
    'summary': 'GM credit approval workflow and credit checks on sale order approvals',
    'author': 'Binary Quest Limited',
    'depends': [
        'custom_sale',
        'sale_approval_agm',
    ],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'views/sale_order_views.xml',
        'views/credit_approval_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
