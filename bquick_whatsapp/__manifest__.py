# -*- coding: utf-8 -*-
{
    'name': "Bquick Whatsapp",
    'summary': """
        Send WhatsApp Messages from Odoo""",
    'description': """
        Send WhatsApp Messages from Odoo
    """,
    'author': "Binary Quest Limited",
    'website': "http://www.binaryquest.com",
    'category': 'Additional Tools',
    'version': '0.1',
    'depends': ['base'],
    'data': [
        'security/ir.model.access.csv',
        'views/inherit_res_company_view.xml',
    ],
    'license': 'OEEL-1',
}
