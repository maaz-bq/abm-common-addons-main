{
    'name': 'Stock Valuation CSR vs BS Report',
    'version': '13.0.1.0.6',
    'category': 'Inventory',
    'sequence': 10,
    'summary': 'Compare current stock valuation (CSR) with balance sheet stock accounts (BS) by category',
    'description': """
        Excel report comparing product-category stock valuation (CSR) from the
        Current Stock Report (product-wise) against stock valuation GL balances (BS)
        on each category's stock valuation account.
    """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': [
        'custom_account_day_book',
        'custom_common_settings',
    ],
    'data': [
        'security/ir.model.access.csv',
        'wizards/stock_valuation_csr_bs_wizard_views.xml',
        'data/remove_cost_gap_moved.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}