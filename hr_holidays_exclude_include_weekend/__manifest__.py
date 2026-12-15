{
    'name': 'Custom Holidays Weekend Exclude or Include',
    'version': "1.0.0",
    'category': "Human Resources",
    'sequence': 1,
    'summary': "Add an option to leave type for excluding weekend / rest days for Odoo v13",
    'description': """Add an option to leave type for excluding weekend / rest days for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': [
        'custom_hr_leave',
    ],
    'data': [
        'views/hr_leave_type.xml',
        'views/inherited_resource_views.xml'
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
}
