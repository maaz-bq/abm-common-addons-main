# -*- coding: utf-8 -*-
{
    'name': "Custom Employee Travelling",
    'version': "1.0.0",
    'category': "Human Resources",
    'sequence': 1,
    "images": ['static/description/icon.png'],
    'summary': "Custom Employee Travelling Scheduling & Expenses Tracker for Odoo v13",
    'description': """Custom Employee Travelling Scheduling & Expenses Tracker for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': ['custom_hr_employee'],
    'data': [
        'views/hr_conveyance_seq.xml',
        'views/conveyance_settings_views.xml',
        'views/hr_conveyance_views.xml',
        'security/ir.model.access.csv',
        'security/security.xml',
        'views/hr_employee_travelling_view.xml',
        'views/templates.xml',
        'reports/hr_employee_travelling_report.xml'
    ],
    'demo': [
        'demo/demo.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
