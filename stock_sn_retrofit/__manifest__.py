# -*- coding: utf-8 -*-
{
    "name": "Stock Serial Number Retrofit",
    "summary": "Bulk-assign unique serial numbers to existing on-hand stock when a "
               "product's tracking is switched to 'By Unique Serial Number'.",
    "version": "13.0.1.0.0",
    "license": "LGPL-3",
    "author": "ABM",
    "category": "Inventory",
    "depends": ["stock"],
    "data": [
        "security/ir.model.access.csv",
        "wizards/sn_retrofit_wizard_views.xml",
    ],
    "installable": True,
    "application": False,
}
