{
    "name": "Bquick Cost Security",
    "summary": "Group based price restriction view",
    "version": "1.0.0",
    "development_status": "Production/Stable",
    "category": "Product",
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    "application": False,
    "installable": True,
    "depends": ["product","custom_purchase_order_lc","custom_purchase_order","custom_manufacture_order","product_cost_security","custom_product_common"],
    "data": ["security/product_cost_security.xml", "views/stock_move_line_views.xml"],
}

