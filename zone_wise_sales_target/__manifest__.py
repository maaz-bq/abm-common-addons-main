{
    "name": "Zone Wise Sales Target",
    "version": "13.0.1.0.0",
    "category": "Sales",
    "summary": "Zone-hierarchy-aware sales and collection targets with achievement tracking.",
    "description": """
Zone Wise Sales Target
======================
Define sales and collection targets at the leaf sales zone (Sales Territory)
and view rolled-up achievement on every parent zone (Area / Region /
Division / Cluster). Achievement is computed from posted customer invoices
(Sales Target) and inbound customer payments (Collection Target) via
parameterised bucket SQL.
""",
    "author": 'Binary Quest Limited',
    "website": "https://www.binaryquest.com",
    "depends": [
        "sale",
        "account",
        "mail",
        "hr",
        "sales_zone",
        "sales_designation",
    ],
    "data": [
        "security/zone_wise_sales_target_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "data/ir_cron.xml",
        "views/sales_zone_target_views.xml",
        "views/sales_zone_target_line_views.xml",
        "views/sale_territory_views.xml",
        "views/sale_area_views.xml",
        "views/sale_region_views.xml",
        "views/sale_division_views.xml",
        "views/sale_cluster_views.xml",
        # "wizards/achievement_dashboard_wizard_views.xml",  # hidden: Achievement Dashboard wizard
        "wizards/reopen_wizard_views.xml",
        "views/menu_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
