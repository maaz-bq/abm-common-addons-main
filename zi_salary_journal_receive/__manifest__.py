# -*- coding: utf-8 -*-
{
    'name': 'ZI Salary Journal Receive',
    'version': '13.0.1.0.16',
    'category': 'Accounting',
    'summary': 'Receive salary journal slices from HRMS as draft vouchers',
    'description': """
Company ERP side of salary journal. Creates draft journal vouchers
from HRMS payloads through S2S Peer.

Pair with zi_salary_journal_send on HRMS.

v1: Accrual JRVs only — one draft move per slice, idempotent on
account.move.ref. Employees are looked up, never created.
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': [
        'bquick_s2s_peer',
        'account',
        'hr',
        'stock',
        'zi_employee_sync_receive',
    ],
    'data': [
        'data/zi_salary_journal_receive_data.xml',
        'views/account_move_views.xml',
    ],
    'installable': True,
    'application': False,
}
