# -*- coding: utf-8 -*-
{
    'name': 'FG Raw Material Consumption Report',
    'version': '13.0.1.8.0',
    'category': 'Manufacturing/Manufacturing',
    'summary': 'Excel report: FG vs RM from Material Conversion with stock opening/closing',
    'description': """
Finished Goods vs Raw Material Consumption Report
=================================================
One Excel file with two sheets:
- Summary: RM opening/closing stock and current vs previous-period consume qty/cost
- Details: FG x RM lines from done Material Conversion documents (qty + cost)
""",
    'author': 'Binary Quest',
    'website': 'https://binaryquest.com',
    'depends': ['mrp', 'report_xlsx', 'custom_manufacture_order'],
    'data': [
        'security/ir.model.access.csv',
        'wizards/fg_rm_consumption_report_wizard_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
