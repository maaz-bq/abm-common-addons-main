# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

{
    'name': 'VAT Management — Sales Sent Report',
    'summary': 'Excel report of VAT API sales (SALESINFO) already sent',
    'version': '13.0.1.0.24',
    'category': 'Accounting',
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': [
        'web',
        'vat_management',
        'report_xlsx',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/vat_sales_sent_report_wizard_views.xml',
        'views/vat_eligible_sale_preview_report_wizard_views.xml',
        'views/vat_api_sent_sale_lines_report_wizard_views.xml',
        'views/vat_eligibility_reconcile_report_wizard_views.xml',
        'views/vat_non_fg_sale_delivery_products_report_wizard_views.xml',
        'views/vat_eligible_purchase_preview_report_wizard_views.xml',
        'views/vat_api_sent_purchase_lines_report_wizard_views.xml',
        'views/vat_purchase_eligibility_reconcile_report_wizard_views.xml',
        'views/vat_non_fg_purchase_receipt_products_report_wizard_views.xml',
        'views/vat_suppliers_on_purchase_receipt_report_wizard_views.xml',
        'views/vat_customers_on_sale_delivery_report_wizard_views.xml',
        'views/vat_ops_dashboard_views.xml',
    ],
    'qweb': [
        'static/src/xml/vat_ops_dashboard.xml',
    ],
    'installable': True,
    'application': False,
}
