{
    'name': "Custom HR Facilities",
    'version': "1.0.0",
    'category': "Human Resources Employee Facilities",
    'sequence': 1,
    'summary': "Employee Facility tracking modulefor Odoo v13",
    'description': """Employee Facility tracking module for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': ['custom_hr_employee'],
    'data': [
        'security/ir.model.access.csv',
        'views/particulars_views.xml',
        'views/inherited_hr_employee_inherit_hr_facilities.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
