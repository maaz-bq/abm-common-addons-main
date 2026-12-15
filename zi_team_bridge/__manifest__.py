# -*- coding: utf-8 -*-
{
    'name': 'ZI Team Bridge',
    'version': '13.0.1.3.16',
    'category': 'Hidden',
    'summary': 'Team v4 S2S access token + user_id act-as for AEL / WBL / GDL',
    'description': """
Shared on AEL, WBL, and GDL.

ZI Team Bridge Managers regenerate a long-lived server-to-server access
token (PDF download). App backend sends Bearer token + user_id on each
call; bridge runs as with_user(user_id). Token does not expire until
regenerated. HRMS leave/attendance stay on HRMS user access_token.
    """,
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': ['base', 'hr', 'sale', 'crm', 'stock', 'product', 'account'],
    'data': [
        'security/zi_team_bridge_security.xml',
        'security/ir.model.access.csv',
        'report/team_v4_access_token_report.xml',
        'views/hrms_team_v4_config_views.xml',
    ],
    'installable': True,
    'application': False,
}
