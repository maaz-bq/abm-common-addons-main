{
    'name': 'Custom HR Advance Salary',
    'version': "1.0.0",
    'category': "Human Resources",
    'sequence': 1,
    'summary': "HR Advance Salary for Odoo v13",
    'description': """Helps you to manage Advance Salary Request of your company's staff for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': ['hr_payroll', 'dev_hr_loan'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/salary_advance.xml',
        'views/salary_structure.xml',
        'views/salary_advance_settings_views.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
}

