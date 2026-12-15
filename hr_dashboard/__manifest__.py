{
    'name': "Custom HR Dashboard",
    'version': "1.0.0",
    'category': "Human Resources",
    'sequence': 1,
    'summary': "Custom HR Dashboard for Odoo v13",
    'description': """Custom HR Dashboard for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': ['hr_payroll', 'hr_timesheet_attendance','hr_recruitment', 'hr_resignation', 'event'],
    'external_dependencies': {
        'python': ['pandas'],
    },
    'data': [
        'security/ir.model.access.csv',
        'report/broadfactor.xml',
        'views/dashboard_views.xml',
    ],
    'qweb': ["static/src/xml/hr_dashboard.xml"],
    'installable': True,
    'application': True,
}