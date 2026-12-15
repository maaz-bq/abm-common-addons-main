# -*- coding: utf-8 -*-
{
    'name': 'Custom Indian - Accounting',
    'version': '2.0.0',
    'category': 'Localization',
    'sequence': 16,
    'summary': 'Custom Indian Accounting for Odoo v13',
    'description': """
        Indian Accounting: Chart of Account.
        ====================================
        
        Indian accounting chart and localization.
        
        Odoo allows to manage Indian Accounting by providing Two Formats Of Chart of Accounts i.e Indian Chart Of Accounts - Standard and Indian Chart Of Accounts - Schedule VI.
        
        Note: The Schedule VI has been revised by MCA and is applicable for all Balance Sheet made after
        31st March, 2011. The Format has done away with earlier two options of format of Balance
        Sheet, now only Vertical format has been permitted Which is Supported By Odoo.
        """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['l10n_in'],
    'data': [
        'security/ir.model.access.csv',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
