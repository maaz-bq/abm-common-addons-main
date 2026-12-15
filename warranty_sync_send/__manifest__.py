# -*- coding: utf-8 -*-
{
    'name': 'Warranty Sync Send',
    'version': '13.0.1.0.0',
    'category': 'Inventory',
    'summary': 'Push warranty events to HRMS through S2S Peer',
    'description': """
Batch warranty event pushes to Odoo 18 HRMS via env['s2s.bridge'].call.

Configure an outbound S2S peer with instance code HRMS. Feature modules pass
event dicts; this module sends them to POST /warranty/sync on HRMS.
    """,
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': ['bquick_s2s_peer'],
    'data': [],
    'installable': True,
    'application': False,
}
