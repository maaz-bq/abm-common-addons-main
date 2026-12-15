{
    'name': 'Sale Multi-level Approval',
    'version': '1.0.0',
    'category': 'Sales',
    'summary': 'Multi-level approval workflow for Sale Orders',
    'description': """
        This module adds a multi-level approval workflow for Sale Orders:
        - agm_approved -> Approve1 (by Audit Team)
        - Approve1 -> Done (by Accounting Team)
    """,
    'author': 'Binary Quest Limited',
    'depends': ['sale', 'sales_security', 'custom_sale', 'sale_approval_core'],
    'data': [
        'security/ir.model.access.csv',
        'views/sale_order_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}