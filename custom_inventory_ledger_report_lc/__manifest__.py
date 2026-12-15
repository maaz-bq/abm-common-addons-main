{
    'name': 'Custom Inventory Ledger Report With LC',
    'version': '1.0.0',
    'category': 'stock',
    'summary': """	
        Custom Inventory Ledger Report / Stock Card
        - Date wise real time inventory calculation along with opening & closing. Stock ledger report helps user to get summary as well as detailed of each days inventory movemenents. 
          stock movement report, stock rotation report.
        - Detailed and Summary report available
        - Date wise calculated opening stock and closing stock
        - Date wise detailed data for each movement
        - Capture  all possible inventory movements and separately visible all IN transactions and OUT transactions in report. (Date wise / Summary)
		""",
    'description': """
        Custom Inventory Ledger Report
        It’s necessary to know inventory movements each day with all possible movements for each product for each warehouse or company and it’s very difficult to manage.
        So we introduced a solution for that and built an Inventory Ledger Report where users can track each day's transactions or summary of all dates together with real calculated opening and closing. 
        This app helps you to track the inventory for specific periods or up to a certain date.
    """,
    'sequence': 27,
    'depends': ['custom_inventory_ledger_report','custom_purchase_order_lc'],
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'images': ['static/description/icon.png'],
    'data': [
        'views/inventory_ledger_report_custom.xml',
        'security/ir.model.access.csv',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'pre_init_hook': 'pre_init_custom',
}
