# -*- coding: utf-8 -*-
{
    'name': 'Lot & Serial Traceability',
    'version': '13.0.1.0.5',
    'category': 'Manufacturing',
    'summary': 'Serial/lot generation rules, pre-generation, BoM enhancements, assembly validation, traceability',
    'description': """
        Integrated Lot & Serial Traceability:
        - Configurable serial/lot generation rules
        - Pre-generation of serials/lots
        - BoM body component and tracked components
        - Assembly process with serial validation
        - Traceability by serial search
    """,
    'author': 'ABM',
    'license': 'LGPL-3',
    'depends': ['mrp', 'stock', 'barcodes', 'custom_manufacture_order'],
    'data': [
        'data/slmo_sequences.xml',
        'security/ir.model.access.csv',
        'views/serial_lot_rule_views.xml',
        'views/mrp_bom_views.xml',
        'views/product_template_views.xml',
        'wizards/serial_lot_pregenerate_wizard_views.xml',
        'views/assembly_traceability_views.xml',
        'wizards/traceability_by_serial_wizard_views.xml',
        
        'views/mrp_production_views.xml',
        'report/lot_serial_zpl_label_templates.xml',
        'report/lot_serial_zpl_reports.xml',
        'report/lot_serial_pdf_paperformats.xml',
        'report/lot_serial_pdf_label_templates.xml',
        'report/lot_serial_pdf_reports.xml',
        'views/stock_production_lot_views.xml',
        'views/stock_move_line_views.xml',
        'views/dynamic_sticker_format_views.xml',
        'views/menu_views.xml',
        'views/slmo_assembly_views.xml',
        'views/single_line_mo2_fg_serial_views.xml',
        'views/single_line_mo2_serials_views.xml',
        'views/single_line_mo2_std_head_views.xml',
        'wizards/lot_sticker_print_wizard_views.xml',
        'wizards/slmo_assembly_touch_wizard_views.xml',
        'views/assets.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
