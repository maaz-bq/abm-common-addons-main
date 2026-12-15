{
    "name": "Web Responsive for Odoo 13",
    "summary": "Web Responsive for Odoo 13",
    "version": "1.0.0",
    "category": "Web Responsive",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    "depends": ['web', 'mail'],
    "data": [
        'views/assets.xml',
        'views/res_users.xml',
        'views/web.xml',
    ],
    'qweb': [
        'static/src/xml/apps.xml',
        'static/src/xml/form_view.xml',
        'static/src/xml/navbar.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
}
