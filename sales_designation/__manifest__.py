{
    "name": "Sales Designation",
    "version": "13.0.1.0.0",
    "category": "Sales",
    "summary": "Sales designation roles (GM/AGM/DSM/RSM/ASM/SO) "
               "tied to the sales-zone hierarchy with auto-maintained "
               "assignment history.",
    "author": "Ogroni Informatix Limited",
    "website": "https://ogroni.net/",
    "depends": [
        "hr",
        "mail",
        "sales_zone",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/sales_designation_security.xml",
        "views/res_country_views.xml",
        "views/sale_cluster_views.xml",
        "views/sale_division_views.xml",
        "views/sale_region_views.xml",
        "views/sale_area_views.xml",
        "views/sale_territory_views.xml",
        "views/hr_employee_views.xml",
        "views/sales_designation_assignment_views.xml",
        "views/menu_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
