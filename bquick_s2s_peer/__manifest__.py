# -*- coding: utf-8 -*-
{
    'name': 'S2S Peer',
    'version': '13.0.1.0.1',
    'category': 'Tools',
    'summary': 'Bearer peer calls between Odoo databases',
    'description': """
Server-to-server bridge between Odoo databases.

Feature modules call env['s2s.bridge'].call(instance_code, path, payload).
Inbound routes use env['s2s.bridge'].accept(request).

Configure instances under Settings → S2S Peer. Domain on an instance is the
outbound base URL. Mark exactly one active instance as this database.
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'external_dependencies': {
        'python': ['requests'],
    },
    'data': [
        'security/s2s_security.xml',
        'security/ir.model.access.csv',
        'data/s2s_data.xml',
        'views/s2s_views.xml',
    ],
    'installable': True,
    'application': False,
}
