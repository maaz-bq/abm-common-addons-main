{
    'name': 'Custom HR Time off',
    'version': "1.0.0",
    'category': "Human Resources",
    'sequence': 1,
    'summary': "Allocate time off and follow time off requests for Odoo v13",
    'description': """Allocate time off and follow time off requests for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': ['custom_hr_employee', 'hr_holidays'],
    'data': [
        'security/ir.model.access.csv',
        'views/inherited_hr_leave_views.xml',
        'views/inherited_hr_leave_allocation_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
