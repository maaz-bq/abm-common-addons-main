{
    'name': 'Sale Approval Service Access',
    'version': '13.0.1.0.1',
    'category': 'Sales',
    'summary': 'Read access to service schedule models for RSM/AGM approvers',
    'author': 'Binary Quest Limited',
    'depends': [
        'sale_approval_core',
        'service_ogroni_gdl',
    ],
    'data': [
        'security/ir.model.access.csv',
    ],
    'installable': True,
    'application': False,
    'auto_install': True,
}
