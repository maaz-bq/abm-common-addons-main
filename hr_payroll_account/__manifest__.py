#-*- coding:utf-8 -*-
{
    'name': 'Payroll Accounting',
    'category': 'Human Resources/Payroll',
    'description': """
        Generic Payroll system Integrated with Accounting.
        ==================================================
        
            * Expense Encoding
            * Payment Encoding
            * Company Contribution Management
        """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['hr_payroll'],
    'data': ['views/hr_payroll_account_views.xml'],
    'demo': ['data/hr_payroll_account_demo.xml'],
    'test': ['../account/test/account_minimal_test.xml'],
    'installable': True,
    'application': True,
    'auto_install': True,
}
