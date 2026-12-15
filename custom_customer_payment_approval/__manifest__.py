{
    'name': 'Customer Payment Approval',
    'version': '13.0.1.0.16',
    'category': 'Accounting/Accounting',
    'summary': 'Multi-level approval workflow on customer account payments',
    'description': """
Adds Sales Officer / Accounts Team / Accounts Manager approval workflow
on inbound customer payments. Posting and invoice allocation are deferred
until final manager approval via custom_multi_invoice_payment finalize logic.
    """,
    'author': 'Binary Quest Limited',
    'depends': [
        'account',
        'mail',
        'sms',
        'sales_security',
        'custom_multi_invoice_payment',
        'ssl_sms_gateway',
    ],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        'data/sms_template_data.xml',
        'views/account_payment_views.xml',
        'views/sms_template_views.xml',
        'views/menus.xml',
        'wizards/reject_return_wizard_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
    'demo': [
        'demo/demo_attachments.xml',
        'demo/demo_users.xml',
        'demo/demo_partners.xml',
        'demo/demo_payments.xml',
    ],
}
