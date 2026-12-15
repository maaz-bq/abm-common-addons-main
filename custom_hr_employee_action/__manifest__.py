# coding=utf-8
{
    'name': "Custom HR Employee Action",
    'version': "1.0.0",
    'category': "Employee History",
    'sequence': 1,
    'summary': "Keep record of employee transfer, promotion/demotion or any others disciplinary action for Odoo v13",
    'description': """Keep record of employee transfer, promotion/demotion or any others disciplinary action for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': [
        'custom_hr_employee'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/inherited_hr_employee_inherit_hr_employee_action_views.xml',
        'views/hr_employee_job_separation_type_views.xml',
        'views/transfer_promotion_demotion_history_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
