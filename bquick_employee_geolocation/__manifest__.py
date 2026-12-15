# -*- coding: utf-8 -*-
{
    'name': 'Bquick Employee Geolocation',
    'summary': 'Employee location maps (SR Current Location, SR Movement)',
    'version': '13.0.1.7.0',
    'category': 'Sales',
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': [
        'web',
        'sale',
        'hr',
        'bquick_geolocation',
        'queue_job',
    ],
    'external_dependencies': {
        'python': ['haversine'],
    },
    'data': [
        'views/res_company_views.xml',
        'security/ir.model.access.csv',
        'data/queue_job_function_data.xml',
        'data/ir_cron_pending_track_geocode.xml',
        'views/assets.xml',
        'views/employee_location_track_views.xml',
        'views/map_dashboard_actions.xml',
        'views/menu.xml',
    ],
    'qweb': [
        'static/src/xml/sr_current_location_dashboard.xml',
        'static/src/xml/sr_movement_dashboard.xml',
    ],
    'installable': True,
    'application': False,
}

