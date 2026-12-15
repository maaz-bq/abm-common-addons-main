{
    'name': 'Advance Inventory Reports',
    'version': '1.0.0',
    'category': 'stock',
    'summary': """	
        Advance Inventory Reports / Inventory Analysis Reports
        - Inventory Turnover Analysis Report / Inventory Turnover Ratio
            Inventory turnover is a ratio showing how many times a company has sold and replaced inventory during a given period.
    
        - Inventory FSN Moving Analysis Report / non moving report / stock movement
            This classification is based on the consumption pattern of the products i.e. movement analysis forms the basis. 
            Here the items are classified into fast moving, slow moving and non-moving on the basis of frequency of transaction. 
    
        - Inventory XYZ Analysis Report
            XYZ Analysis is always done for the current Stock in Inventory and aims at classifying the items into three classes on the basis of their Inventory values.
            
        - Inventory FSN with XYZ Analysis Report / FSN-XYZ Analysis / FSN XYZ Analysis
            FSN Classification analysis along with XYZ Classification
            
        - Inventory Age Report / stock ageing / Inventory ageing / stock age
            Inventory age report is useful to determine how oldest your inventories are.
            It gives you detailed analysis products wise about oldest inventories at company level.
        
        - Inventory Age Breakdown Report 
            Inventory age breakdown report is useful to determine how oldest your inventories are.
            It gives you detailed breakdown analysis products wise about oldest inventories at company level.
            
        - Inventory Overtsock Report / Excess Inventory Report  
            Excess Inventory Report is used to capture all products which are having overstock than needed.
        
        - Stock Movement Report / Stock Rotation Report
            Stock movement report is used to capture all the transactions of products between specific time frame.   
   
        - Inventory Out Of Stock Report / inventory coverage report / outofstock report
            Inventory OutOfStock Report is used to capture all products which are having demand but stock shortage as well.

	- Advanced Inventory Reports / All in one inventory reports / all in one reports
	Reports used to analyse inventories by different inventory management techniques.
		""",
    'description': """
        Advance Inventory Reports / Inventory Analysis Reports
        ===================================================================
        - Inventory Turnover Analysis Report
            Inventory turnover is a ratio showing how many times a company has sold and replaced inventory during a given period.
    
        - Inventory FSN Moving Analysis Report
            This classification is based on the consumption pattern of the products i.e. movement analysis forms the basis. 
            Here the items are classified into fast moving, slow moving and non-moving on the basis of frequency of transaction. 
    
        - Inventory XYZ Analysis Report
            XYZ Analysis is always done for the current Stock in Inventory and aims at classifying the items into three classes on the basis of their Inventory values.
            
        - Inventory FSN with XYZ Analysis Report
            FSN Classification analysis along with XYZ Classification
            
        - Inventory Age Report
            Inventory age report is useful to determine how oldest your inventories are.
            It gives you detailed analysis products wise about oldest inventories at company level.
        
        - Inventory Age Breakdown Report
            Inventory age breakdown report is useful to determine how oldest your inventories are.
            It gives you detailed breakdown analysis products wise about oldest inventories at company level.
            
        - Inventory Overtsock Report / Excess Inventory Report  
            Excess Inventory Report is used to capture all products which are having overstock than needed.
        
        - Stock Movement Report / Stock Rotation Report
            Stock movement report is used to capture all the transactions of products between specific time frame.   
   
        - Inventory Out Of Stock Report
            Inventory OutOfStock Report is used to capture all products which are having demand but stock shortage as well.
    """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['sale_stock', 'custom_common_settings'],
    'images': ['static/description/icon.png'],
    'data': [
        'views/stock_movement_report.xml',
        'views/inventory_turnover_analysis_report.xml',
        'views/inventory_fsn_analysis_report.xml',
        'views/inventory_xyz_analysis_report.xml',
        'views/inventory_fsn_xyz_analysis_report.xml',
        'views/inventory_overstock_report.xml',
        'views/inventory_outofstock_report.xml',
        'views/inventory_age_report.xml',
        'views/inventory_age_breakdown_report.xml',
        'reports/stock_movement_summary_report.xml',
        'wizard/stock_movement_summary_wizard_views.xml',
        'wizard/stock_movement_product_wizard_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'pre_init_hook': 'pre_init',
}
