{
    'name': 'Stock Notification',
    'summary': "Get notified when product stock falls below minimum levels.",
    'version': '0.0.2',
    'category': 'Inventory',
    'website': "http://www.binaryquest.com/",
    'description': """
        This module automatically sends email notifications and whatsapp message when product stock falls below the defined minimum quantity.
        - Triggers alerts based on stock moves reaching the "Done" state.
        - Notifies only users who have opted in for stock alerts.
    """,
    'author': 'Binary Quest Limited',
    'maintainer': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': ['custom_product_common', 'stock', 'mail', 'bquick_whatsapp'],
    'data': [
        'views/res_users_config.xml',
        'views/stock_location_config.xml',
        'data/ir_cron_job.xml',
    ],
    'demo': [],
    'installable': True,
    'application': False,
    'auto_install': False,
}
