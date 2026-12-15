{
    'name': 'Custom HR Company Policy',
    'version': "1.0.0",
    'category': "Human Resources",
    'sequence': 1,
    'summary': "Manage Company Policies for Odoo v13",
    'description': """Manage Company Policies for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': ['base', 'hr_dashboard'],
    'data': [
            'views/res_company.xml'
        ],
    'qweb': ['static/src/xml/dashboard_view.xml'],
    'installable': True,
    'application': True,
    'auto_install': False,
}