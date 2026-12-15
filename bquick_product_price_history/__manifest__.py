{
    'name': 'Bquick Product Price History',
    'version': '1.0.4',
    'author': 'Binary Quest Limited',
    'maintainer': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'website': "http://www.binaryquest.com/",
    'category': 'Inventory',
    'summary': 'This module generates the price history of products.',
    'depends': [
        'product', 'account', 'purchase', 'stock', 'contacts',
        'custom_purchase_order_lc', 'mail',
    ],
    # 'depends': ['product', 'account', 'purchase','stock','contacts'],
    'data': [
        'security/ir.model.access.csv',
        'views/product_price_history_tree_view.xml',
        'views/product_cost_history_alert_views.xml',
    ],
    'installable': True,  
}
