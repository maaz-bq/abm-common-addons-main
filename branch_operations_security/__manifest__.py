{
    'name': 'Branch Operations Security',
    'version': '13.0.1.0.0',
    'category': 'Hidden/Security',
    'summary': 'Branch officer access control for sale orders',
    'description': """
Branch Operations Security
==========================
Defines the *Branch Officer* group (``group_branch_officer``), which scopes
sale order access for branch users:

- View / edit / create only their own draft quotations
  (``sale.order`` in ``draft`` state created by the user).
- View (read only) ``done`` sale orders at their own branch
  (``sale.order.shop_id == res.users.work_location_id``).
    """,
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': [
        'sale',
        'stock',
        'custom_sale',
        'custom_common_settings',
        'service_ogroni_gdl',
    ],
    'data': [
        'security/branch_operations_groups.xml',
        'security/ir.model.access.csv',
        'security/branch_operations_rules.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
