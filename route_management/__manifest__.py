{
    "name": "Route Management",
    "version": "13.0.1.0.33",
    "category": "Sales",
    "summary": "Define customer routes by sales territory and schedule them for sales officers.",
    "description": """
Route Management
================
Create routes under a sales territory, attach ordered customer points, assign
routes to sales officers, and generate daily route schedules.
""",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "license": "LGPL-3",
    "depends": [
        "web",
        "sale",
        "hr",
        "mail",
        "sales_zone",
        "sales_designation",
        "custom_common_settings",
        "bquick_geolocation",
        "queue_job",
    ],
    "data": [
        "security/route_management_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "views/assets.xml",
        "views/route_views.xml",
        "views/sale_territory_select_views.xml",
        "views/route_schedule_views.xml",
        "views/route_schedule_visit_views.xml",
        "views/res_partner_route_add_views.xml",
        "views/hr_employee_views.xml",
        "views/hr_employee_route_assignment_views.xml",
        "wizard/route_add_customers_wizard_views.xml",
        "wizard/route_schedule_generate_wizard_views.xml",
        "views/menu_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
