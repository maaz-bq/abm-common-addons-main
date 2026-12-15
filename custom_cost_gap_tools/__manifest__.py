{
    'name': 'Custom Cost Gap Tools',
    'version': '13.0.1.0.4',
    'category': 'Inventory',
    'sequence': 11,
    'summary': 'SVL vs physical gap analysis and SVL realign to quant on-hand',
    'description': """
        Developer and finance tooling for stock valuation drift:
        - SVL vs physical gap analysis wizard (move-line physical vs SVL)
        - Queued server actions on channel server_action:
          Sync Other Cost, SVL Adjustment (qty/value), SVL qty/value check,
          Refresh SVL to quant on-hand (selected / all)
    """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': [
        'queue_job',
        'stock_account',
        'custom_stock',
        'custom_common_settings',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/svl_realign_queue_job.xml',
        'views/cost_gap_svl_check_run_views.xml',
        'data/svl_refresh_server_actions.xml',
        'wizards/stock_svl_physical_gap_wizard_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}