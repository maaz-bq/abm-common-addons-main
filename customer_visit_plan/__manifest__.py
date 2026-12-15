# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

{
    'name': 'Customer Visit Plan',
    'summary': 'Plan and log customer visits per employee by date range',
    'version': '13.0.1.0.0',
    'category': 'Human Resources',
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': ['hr', 'date_range', 'bquick_geolocation'],
    'data': [
        'data/ir_sequence_data.xml',
        'data/queue_job_function_data.xml',
        'data/ir_cron_geocode_retry.xml',
        'security/customer_visit_plan_security.xml',
        'security/ir.model.access.csv',
        'views/assets.xml',
        'views/customer_visit_plan_views.xml',
        'views/customer_visit_plan_line_views.xml',
        'views/customer_visit_plan_day_views.xml',
        'views/customer_visit_plan_day_line_views.xml',
        'views/res_partner_views.xml',
        'wizard/customer_visit_plan_day_line_add_wizard_views.xml',
        'wizard/customer_visit_plan_current_location_map_wizard_views.xml',
        'wizard/customer_visit_plan_employee_points_map_wizard_views.xml',
        'views/customer_visit_plan_menu.xml',
    ],
    'qweb': [],
    'installable': True,
    'application': False,
}
