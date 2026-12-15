# -*- coding: utf-8 -*-
{
    'name': 'ZI Employee Sync Receive',
    'version': '13.0.1.0.11',
    'category': 'Human Resources',
    'summary': 'Receive employee creates from HRMS',
    'description': """
Company ERP side of employee sync. Receives employee payloads from HRMS
through S2S Peer. Pair with zi_employee_sync_send on HRMS.

A new employee ID is created with a related Internal User (login = Employee
ID) on the same home partner. An ID that already exists keeps its other
fields, and Job Location plus Address are updated when the payload includes
them. Work locations are linked by Location No and are never created. Rows
that cannot be created are returned in failed with a human-readable reason.
The request body is not logged.
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': ['bquick_s2s_peer', 'hr', 'stock'],
    'data': [
        'data/zi_employee_sync_receive_data.xml',
    ],
    'installable': True,
    'application': False,
}
