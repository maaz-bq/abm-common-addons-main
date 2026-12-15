{
    'name': 'Custom Purchase Report',
    'version': '13.0.1.0.2',
    'category': 'Purchases',
    'summary': 'Product wise purchase report (PDF / Excel)',
    'description': """
Product Wise Purchase Report with filters for date range, purchase type,
category, products, and optional last-purchase-only mode.
    """,
    'author': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'license': 'LGPL-3',
    'depends': [
        'purchase',
        'custom_purchase_order',
        'custom_purchase_order_lc',
        'custom_common_settings',
        'custom_product_common',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/product_wise_purchase_report_wizard_views.xml',
        'reports/product_wise_purchase_report_pdf_templates.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}