{
    'name': 'Parent Account (Chart of Account Hierarchy)',
    'version': '1.0.0',
    'category': 'Accounting',
    'sequence': 1,
    'summary': 'Parent Account (Chart of Account Hierarchy) for Odoo v13',
    'description': """This module 
        * Adds new type 'view' in account type
        * Adds parent account in account
        * Adds Chart of account hierarchy view
        * Adds credit, debit and balance in account
        * Shows chart of account based on the date and target moves we have selected
        * Provide PDF and XLS reports
    - Need to set the group show chart of account structure to view the chart of account hierarchy.""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['custom_common_settings'],
    'data': [
        'security/account_parent_security.xml',
        'views/account_view.xml',
        'views/open_chart.xml',
        'data/account_type_data.xml',
        'views/account_parent_template.xml',
        'views/report_coa_hierarchy.xml',
        'views/inherited_account_move_inherit_account_parent.xml',
        'data/fiscal_year_menu.xml',
        'wizard/coa_export.xml',
    ],

    'qweb': [
        'static/src/xml/account_parent_backend.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': '_assign_account_parent',
}

