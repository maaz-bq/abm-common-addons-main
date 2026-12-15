{
    'name': 'SSL SMS Gateway',
    'version': '1.0.0',
    'category': 'Tools',
    'summary': 'SSL Wireless Push SMS Connectivity API v3 integration for Odoo 13',
    'description': """
        Integrates SSL Wireless Push SMS Gateway (API v3.0.0).
        Provides custom_send_sms_api(mobile, msg_text) on sms.api for use by
        payment notifications, service orders, etc.
    """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['sms', 'phone_validation'],
    'data': [
        'security/ir.model.access.csv',
        'views/ssl_sms_config_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
