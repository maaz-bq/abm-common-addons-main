{
    'name': "Custom User Activity Audit",
    'summary': """
            User Activity Audit - User Log, Log Report, Record Log, Record Info, Record Information, User Activity, Record History, Log History for Odoo v13 
        """,
    'description': """
            User Activity Audit - User Log, Log Report, Record Log, Record Info, Record Information, User Activity, Record History, Log History for Odoo v13 
        """,
    'category': 'Extra Tools',
    "version": "1.0.0",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['custom_common_settings', 'mail', 'web', 'custom_extension'],
    'data': [
        'security/group.xml',
        'security/ir.model.access.csv',
        'views/audit_log.xml',
        'views/audit_config.xml',
        'views/mail_tracking_value.xml',
        'views/audit_log_detail.xml',
        'views/audit_delete.xml',
        'views/action.xml',
        'views/menu.xml',
        'views/web_assets.xml',
        'data/audit_type.xml'
    ],

    # 'qweb': [
    #     "static/src/xml/*.xml",
    # ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
