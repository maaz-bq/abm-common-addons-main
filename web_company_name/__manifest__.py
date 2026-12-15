{
    'name': 'Web Debranding Company',
    'version': '1.0.0',
    'category': 'Tools',
    'summary': 'Web Debranding Company for Odoo v13',
    'description': 'Web Debranding Company for Odoo v13',
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['base','web',],
    'qweb': [
        "static/src/xml/menu.xml",
    ],
    'data': [
        'views/templates.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
