{
    'name': "Custom All API",
    'version': "1.0.0",
    'category': "Others",
    'sequence': 1,
    'summary': "Custom All API for Odoo v13",
    'description': """Custom Mobile API for Odoo v13""",
    'author': "Ogroni Informatix Limited",
    'company': "Ogroni Informatix Limited",
    'maintainer': "Ogroni Informatix Limited",
    'website': 'https://ogroni.net/',
    'depends': [
        'hr_salary_advance',
        'custom_product_common',
        'hr_holidays_exclude_include_weekend',
        'custom_crm_common',
        'customer_visit_plan',
        'bquick_geolocation',
        'bquick_employee_geolocation',
    ],
    'external_dependencies': {
        'python': ['pandas'],
    },
    'data': [
        'security/ir.model.access.csv',
        'views/inherited_employee_views.xml',
        'data/app_image_delete_cron.xml',
        'wizard/app_attendance_report_views.xml'
    ],
    #'qweb': ["static/src/xml/my_dashboard.xml"],
    'installable': True,
    'application': True,
}